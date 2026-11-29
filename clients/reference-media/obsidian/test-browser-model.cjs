const { test } = require('node:test');
const assert = require('node:assert/strict');
const { library, browse, collectionLabel } = require('./model.cjs');
const member = (source, collection_id, item_id, ordinal, active = 1) => ({ source, collection_id, item_id, ordinal, active });
const item = (source, id, key, date) => ({ source, id, source_key: key, metadata: { title: key, source_created: date } });
const asset = (n, key, ordinal, source = 'instagram') => ({ id: String(n).repeat(64), path: `objects/${String(n).repeat(64)}.jpg`, created: 999 - n, origins: [{ source, source_key: key, ordinal }] });
function catalog() { return {
  collections: [
    { source: 'instagram', id: 'all', title: 'All Posts', active: 1 },
    { source: 'instagram', id: 'grind', title: 'Grind', active: 1 },
    { source: 'yaay', id: 'grind', title: 'Travel', active: 1 },
    { source: 'yaay', id: 'child', title: 'Cinematic', parent: 'grind', active: 1 },
  ],
  items: [item('instagram', '1', 'instagram:Grind', 300), item('instagram', '2', 'instagram:Samurai', 100), item('yaay', 'alias', 'instagram:Samurai', 100), item('instagram', '3', 'instagram:Pending', 200), item('instagram', '4', 'instagram:Removed', null)],
  memberships: [member('instagram', 'grind', '1', 1), member('instagram', 'grind', '3', 0), member('instagram', 'grind', '4', 2, 0), member('instagram', 'all', '2', 0), member('yaay', 'child', 'alias', 0), member('yaay', 'child', 'alias', 1)],
  assets: [asset(1, 'instagram:Samurai', 1), asset(2, 'instagram:Samurai', 0), asset(3, 'instagram:Grind', 0)],
  acquisitions: [{ source_key: 'instagram:Grind', status: 'archived' }, { source_key: 'instagram:Pending', status: 'retry' }],
}; }
test('exact membership precedes search; pending posts count, historical entries stay separate', () => {
  const lib = library(catalog());
  assert.deepEqual(browse(lib, 'instagram', 'grind').map(p => p.key), ['instagram:Pending', 'instagram:Grind']);
  assert.deepEqual(browse(lib, 'instagram', 'grind', { search: 'Samurai' }), []);
  assert.deepEqual(browse(lib, 'instagram', 'grind', { history: true }).map(p => p.key), ['instagram:Removed']);
  assert.equal(browse(lib, 'instagram', 'grind')[0].status, 'retry');
});
test('one post per cross-source identity, ordered carousel, independent memberships and genuine hierarchy', () => {
  const lib = library(catalog()), post = browse(lib, 'yaay', 'child')[0];
  assert.equal(browse(lib, 'yaay', 'child').length, 1);
  assert.equal(post.origins.length, 2);
  assert.deepEqual(post.assets.map(a => a.id[0]), ['2', '1']);
  assert.equal(post.memberships.length, 3);
  assert.equal(collectionLabel(lib, 'yaay', 'child'), 'Yaay / Travel / Cinematic');
  assert.equal(collectionLabel(lib, 'instagram', 'grind'), 'Instagram / Grind');
});
test('chronology uses publication time, never acquisition time; unknown dates sort last', () => {
  const data = catalog();
  data.items.push(item('yaay', 'legacy', 'yaay:legacy', '2026-11-04 10:00:00'));
  data.memberships.push(member('yaay', 'child', 'legacy', 2));
  const lib = library(data);
  assert.deepEqual(browse(lib, 'instagram', 'grind', { order: 'newest' }).map(p => p.key), ['instagram:Grind', 'instagram:Pending']);
  assert.deepEqual(browse(lib, 'instagram', 'grind', { order: 'oldest' }).map(p => p.key), ['instagram:Pending', 'instagram:Grind']);
  assert.equal(lib.posts.find(p => p.key === 'yaay:legacy').published, null, 'legacy save dates are not publication dates');
  assert.equal(lib.posts.find(p => p.key === 'instagram:Samurai').published, 100000);
});

test('folder navigation exposes one ordered level, preserves native flat IDs and scopes search', () => {
  const { childCollections, collectionTrail } = require('./model.cjs');
  const data = catalog();
  data.collections.push({ source: 'yaay', id: 'deep', title: 'Food', parent: 'child', ordinal: 0, active: 1 });
  data.collections.push({ source: 'yaay', id: 'empty', title: 'Empty', ordinal: -1, active: 1 });
  const lib = library(data);
  assert.deepEqual(childCollections(lib, 'yaay').map(c => c.id), ['empty', 'grind']);
  assert.deepEqual(childCollections(lib, 'yaay', 'grind').map(c => c.id), ['child']);
  assert.deepEqual(childCollections(lib, 'yaay', null, 'Food'), [], 'search stays at the displayed level');
  assert.deepEqual(childCollections(lib, 'yaay', 'child', 'food').map(c => c.id), ['deep']);
  assert.deepEqual(collectionTrail(lib, 'yaay', 'deep').map(c => c.id), ['grind', 'child', 'deep']);
  assert.deepEqual(childCollections(lib, 'instagram').map(c => c.id), ['all', 'grind']);
  assert.deepEqual(childCollections(lib, 'instagram', 'grind'), [], 'no artificial Instagram parent');
  assert.equal(browse(lib, 'yaay', 'grind').length, 0, 'child posts are not added to parent counts');
  assert.equal(browse(lib, 'yaay', 'child').length, 1);
});

test('Yaay browsing selects the current native saved version while Instagram retains the original', () => {
  const original = { id: 'a'.repeat(64), path: `objects/${'a'.repeat(64)}.jpg`, origins: [{ source_key: 'instagram:A', source: 'instagram', id: 'i', ordinal: 0 }] };
  const saved = { id: 'b'.repeat(64), path: `objects/${'b'.repeat(64)}.jpg`, origins: [{ source_key: 'instagram:A', source: 'yaay', id: 's', ordinal: 0, saved_version: 'current' }] };
  const old = { id: 'c'.repeat(64), path: `objects/${'c'.repeat(64)}.jpg`, origins: [{ source_key: 'instagram:A', source: 'yaay', id: 's', ordinal: 0, saved_version: 'old' }] };
  const lib = library({ assets: [original, old, saved], items: [{ source: 'instagram', id: 'i', source_key: 'instagram:A', metadata: {} }, { source: 'yaay', id: 's', source_key: 'instagram:A', metadata: {} }], collections: [], current_saved_versions: [{saved_id: 's', version: 'current'}], memberships: [{source:'instagram', collection_id:'all', item_id:'i', active:1, ordinal:0}, {source:'yaay', collection_id:'all', item_id:'s', active:1, ordinal:0}] });
  assert.deepEqual(browse(lib, 'instagram', 'all')[0].assets.map(a => a.id), [original.id]);
  assert.deepEqual(browse(lib, 'yaay', 'all')[0].assets.map(a => a.id), [saved.id]);
});

test('a pending Yaay variant does not label a completed Instagram original incomplete', () => {
  const data = catalog();
  data.acquisitions[0] = { source_key: 'instagram:Grind', status: 'partial', members: [{ id: '3'.repeat(64), ordinal: 0, via: 'instagram' }] };
  assert.equal(browse(library(data), 'instagram', 'grind').find(p => p.key === 'instagram:Grind').status, 'archived');
});
