// Owner-run test. Keep passwords, cookies, PKCE parameters and tickets in memory.
import {execFileSync} from "node:child_process";
import {createHash, randomBytes} from "node:crypto";
import https from "node:https";

const base = "https://hermes.rafael.media";
const state = randomBytes(24).toString("base64url");
const verifier = randomBytes(48).toString("base64url");
const challenge = createHash("sha256").update(verifier).digest("base64url");
const params = new URLSearchParams({
  provider:"basic", state, code_challenge_method:"S256", code_challenge:challenge,
  redirect_uri:"http://127.0.0.1:39779/callback"
});
const call = (path, data, extra = {}) => fetch(base + path, {
  redirect:"manual", method:data ? "POST" : "GET",
  headers:{Origin:base,"Content-Type":"application/json",...extra},
  body: data ? JSON.stringify(data) : undefined, signal:AbortSignal.timeout(12000)
});
async function checked(stage, response, status=200) {
  const res = await response;
  console.log(stage, res.status);
  if(res.status !== status) throw new Error();
  return res;
}
async function socket(ticket) {
  await new Promise((resolve,reject) => {
    const req = https.request(base + "/api/ws?ticket=" + encodeURIComponent(ticket), {
      headers: {Origin:base, Connection:"Upgrade", Upgrade:"websocket",
        "Sec-WebSocket-Key":randomBytes(16).toString("base64"),"Sec-WebSocket-Version":"13"}
    });
    req.on("upgrade", (res, connection, head) => {
      console.log("Authenticated WebSocket",res.statusCode);
      const deadline=setTimeout(()=>{connection.destroy();reject();},15000);
      connection.on("error",reject);
      let data=head;
      function read(chunk){
        data=Buffer.concat([data,chunk]);
        if(data.length<2)return;
        const type=data[0]&15;
        let length=data[1]&127, offset=2;
        if(length===126){
          if(data.length<4)return;
          length=data.readUInt16BE(2);
          offset=4;
        }
        if(data.length<offset+length)return;
        clearTimeout(deadline);
        connection.off("data",read);
        // Acknowledge the first server message and close with a masked Close frame.
        connection.end(Buffer.concat([Buffer.from([136,128]),randomBytes(4)]));
        if(res.statusCode!==101 || type!==1)return reject();
        try {
          const first=JSON.parse(data.subarray(offset,offset+length).toString());
          if(!first || first.error)return reject();
          console.log("First authenticated application message received");
          resolve();
        } catch { reject(); }
      }
      connection.on("data",read);
      read(Buffer.alloc(0));
    });
    req.on("response", res=>{console.log("WebSocket denied",res.statusCode);res.resume();reject();});
    req.on("error",reject);
    req.setTimeout(10000,()=>req.destroy(new Error()));
    req.end();
  });
}
async function test() {
  const status=await (await checked("Gateway",call("/api/status"))).json();
  if (!status.auth_required || !status.auth_providers.includes("basic")) throw new Error();
  await checked("Private sessions without login",call("/api/sessions"),401);
  const auth=await checked("Native authorization",call("/auth/native/authorize?"+params),302);
  if(!["/login",base+"/login"].includes(auth.headers.get("location"))) throw new Error();
  const cookie=auth.headers.getSetCookie().map(x=>x.split(";")[0]).join("; ");
  const password=execFileSync("/usr/bin/ssh",["-o","StrictHostKeyChecking=yes","-o","BatchMode=yes","root@192.168.0.250","--","cat /root/.config/hermes116/app-password"],{encoding:"utf8",stdio:["ignore","pipe","ignore"]}).trim();
  const login=await checked("Private sign-in",call("/auth/password-login",
    {provider:"basic",username:"rafael",password},{Cookie:cookie}));
  const redirect=new URL((await login.json()).next);
  if(redirect.searchParams.get("state")!==state || redirect.origin!=="http://127.0.0.1:39779") throw new Error();
  const grant=await checked("Native code exchange",call("/auth/native/token",
    {code:redirect.searchParams.get("code"),code_verifier:verifier}));
  const session=await grant.json();
  const loginId=grant.headers.get("x-hermes-login-id");
  const headers={Authorization:"Bearer "+session.access_token};
  try {
    if(!loginId||"login_id" in session) throw new Error();
    console.log("Mobile-compatible login header present");
    await checked("Account",call("/api/auth/me",null,headers));
    await checked("Sessions",call("/api/sessions",null,headers));
    const {ticket}=await (await checked("Socket ticket",call("/api/auth/ws-ticket",{},headers))).json();
    await socket(ticket);
  } finally {
    const end=await call("/auth/native/logout",{login_id:loginId,token:session.refresh_token || session.access_token,access_token:session.access_token},headers);
    console.log("Test session logout",end.status);
    if(!end.ok)throw new Error();
    await checked("Revoked session",call("/api/auth/me",null,headers),401);
  }
}
test().catch(()=>{console.error("Gateway check incomplete. All sensitive response details suppressed.");process.exitCode=1;});
