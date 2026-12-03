PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
-- SSH-only destination: deliberately no server-side ping or LAN exposure.
CREATE TEMP TABLE codex_guard (valid INTEGER CHECK(valid = 1));
INSERT INTO codex_guard SELECT count(*) = 1 FROM board WHERE name='Admin' AND is_public=0;
INSERT INTO app(id, name, description, icon_url, href, ping_url)
VALUES ('dhlcodexdesktopapp0001', 'Codex desktop · SSH tunnel',
        'Start clients/codex-dev/open-desktop.sh on this computer first. Remote work continues when disconnected.',
        'https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/openai.svg',
        'http://127.0.0.1:6080/vnc.html?autoconnect=1&resize=remote', NULL)
ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description,
  icon_url=excluded.icon_url, href=excluded.href, ping_url=excluded.ping_url;
INSERT INTO item(id, board_id, kind, options, advanced_options)
SELECT 'dhlcodexdesktopitem001', id, 'app',
  '{"json":{"appId":"dhlcodexdesktopapp0001","openIn":"newTab","pingEnabled":false,"showTitle":true,"layout":"column","descriptionDisplayMode":"tooltip"}}',
  '{"json":{}}'
FROM board WHERE name='Admin' AND is_public=0
ON CONFLICT(id) DO UPDATE SET options=excluded.options;
INSERT INTO item_layout(item_id, section_id, layout_id, x_offset, y_offset, width, height)
SELECT 'dhlcodexdesktopitem001',
  (SELECT id FROM section WHERE board_id=layout.board_id ORDER BY id LIMIT 1),
  layout.id, 0,
  coalesce((SELECT max(y_offset+height) FROM item_layout WHERE layout_id=layout.id), 0), 1, 1
FROM layout JOIN board ON board.id=layout.board_id WHERE board.name='Admin' AND board.is_public=0
ON CONFLICT(item_id, section_id, layout_id) DO NOTHING;
DROP TABLE codex_guard;
COMMIT;
