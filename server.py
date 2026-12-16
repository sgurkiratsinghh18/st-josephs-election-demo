#!/usr/bin/env python3
"""Public demonstration server for St. Joseph's school elections. Demo data only."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import json, os, secrets, time

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DATA = ROOT / "data.json"
ADMIN_ID = os.environ.get("ADMIN_ID", "demo-admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "10000"))
HOUSES = ["Blue House", "Green House", "Yellow House", "Red House"]
POSITIONS = [
 ("head_boy","Head Boy",False),("head_girl","Head Girl",False),
 ("house_captain_boys","House Captain — Boys",True),
 ("house_captain_girls","House Captain — Girls",True),
 ("house_vice_captain_boys","House Vice-Captain — Boys",True),
 ("house_vice_captain_girls","House Vice-Captain — Girls",True)]
SAMPLE = {
 "head_boy":[("Aarav Sharma","11-C","12",""),("Vivaan Patel","11-B","8",""),("Arjun Verma","11-A","15","")],
 "head_girl":[("Ananya Singh","11-C","7",""),("Aadhya Jain","11-B","11",""),("Siya Gupta","11-A","4","")],
 "house_captain_boys":[("Ayaan Khanna","11-C","21","Blue House"),("Rohan Das","11-B","17","Green House"),("Kabir Mehta","11-A","9","Yellow House"),("Ishaan Roy","11-C","14","Red House")],
 "house_captain_girls":[("Kiara Nair","11-C","6","Blue House"),("Myra Sahu","11-B","10","Green House"),("Diya Sharma","11-A","13","Yellow House"),("Pari Malhotra","11-C","5","Red House")],
 "house_vice_captain_boys":[("Dev Malhotra","11-B","19","Blue House"),("Aditya Rao","11-C","18","Green House"),("Reyansh Jain","11-A","22","Yellow House"),("Rudra Sen","11-B","16","Red House")],
 "house_vice_captain_girls":[("Avni Kapoor","11-B","3","Blue House"),("Navya Mishra","11-C","8","Green House"),("Tara Joshi","11-A","2","Yellow House"),("Riya Bose","11-B","12","Red House")]}
VOTERS={"11-C|901":"Blue House","11-C|902":"Green House","11-C|903":"Yellow House","11-C|904":"Red House"}

def fresh():
 positions=[]
 for key,label,house_req in POSITIONS:
  positions.append({"id":key,"label":label,"house_required":house_req,
   "candidates":[{"id":key+"_"+str(i+1),"name":n,"class":cl,"roll_no":r,"house":h,"votes":0}
                 for i,(n,cl,r,h) in enumerate(SAMPLE[key])]})
 return {"title":"St. Joseph's Sr. Sec. School — Student Council Election Demo","open":False,
         "demo":True,"positions":positions,"voted":[],"total_ballots":0}
def load():
 if DATA.exists():
  try: return json.loads(DATA.read_text("utf-8"))
  except Exception: pass
 return fresh()
state=load()
def save(): DATA.write_text(json.dumps(state,ensure_ascii=False,indent=2),"utf-8")
def candidate_rows():
 return [{"id":p["id"],"label":p["label"],"house_required":p["house_required"],
          "candidates":[{k:c[k] for k in ("id","name","class","roll_no","house")} for c in p["candidates"]]}
         for p in state["positions"]]
def tally():
 return [{"label":p["label"],"candidates":[{**{k:c[k] for k in ("name","class","roll_no","house")},
       "votes":c["votes"]} for c in p["candidates"]],
       "total":sum(c["votes"] for c in p["candidates"])} for p in state["positions"]]
def read_body(h):
 try:
  n=int(h.headers.get("Content-Length","0"))
  if n<1 or n>250000: return {}
  return json.loads(h.rfile.read(n).decode("utf-8"))
 except Exception: return {}
class App(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args): print("%s %s"%(self.log_date_time_string(),fmt%args))
 def send(self,status,body,ctype="application/json; charset=utf-8",extra=None):
  self.send_response(status); self.send_header("Content-Type",ctype)
  self.send_header("X-Content-Type-Options","nosniff"); self.send_header("X-Frame-Options","DENY")
  self.send_header("Referrer-Policy","no-referrer"); self.send_header("Cache-Control","no-store")
  if extra:
   for k,v in extra.items(): self.send_header(k,v)
  self.end_headers(); self.wfile.write(body if isinstance(body,bytes) else body.encode("utf-8"))
 def js(self,obj,status=200,extra=None): self.send(status,json.dumps(obj,ensure_ascii=False),extra=extra)
 def admin(self):
  cookie=self.headers.get("Cookie","")
  token=next((x.split("=",1)[1] for x in cookie.split(";") if x.strip().startswith("demo_admin=")),"")
  return bool(token and token in SESS and SESS[token]>time.time())
 def do_GET(self):
  path=urlparse(self.path).path
  if path=="/healthz": return self.js({"ok":True})
  if path=="/api/state": return self.js({"title":state["title"],"open":state["open"],"houses":HOUSES,"positions":candidate_rows(),"demo":True})
  if path=="/api/admin/results":
   if not self.admin(): return self.js({"error":"Admin sign-in required."},401)
   return self.js({"total_ballots":state["total_ballots"],"results":tally(),"open":state["open"]})
  file=PUBLIC/"index.html" if path=="/" else PUBLIC/path.lstrip("/")
  if not file.resolve().is_relative_to(PUBLIC.resolve()) or not file.is_file(): return self.send(404,"Not found","text/plain")
  ctype="image/webp" if file.suffix==".webp" else "text/html; charset=utf-8" if file.suffix==".html" else "application/octet-stream"
  return self.send(200,file.read_bytes(),ctype)
 def do_POST(self):
  path=urlparse(self.path).path; body=read_body(self)
  if path=="/api/admin/login":
   if body.get("id")!=ADMIN_ID or not ADMIN_PASSWORD or not secrets.compare_digest(str(body.get("password","")),ADMIN_PASSWORD):
    return self.js({"error":"Incorrect admin ID or password."},401)
   token=secrets.token_urlsafe(32); SESS[token]=time.time()+3600
   return self.js({"ok":True},extra={"Set-Cookie":f"demo_admin={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=3600"})
  if path.startswith("/api/admin/") and not self.admin(): return self.js({"error":"Admin sign-in required."},401)
  if path=="/api/admin/logout":
   return self.js({"ok":True},extra={"Set-Cookie":"demo_admin=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"})
  if path=="/api/admin/status":
   state["open"]=bool(body.get("open")); save(); return self.js({"ok":True,"open":state["open"]})
  if path=="/api/vote":
   if not state["open"]: return self.js({"error":"Voting is currently closed."},403)
   cl=str(body.get("class","")).strip().upper(); roll=str(body.get("roll_no","")).strip()
   house=str(body.get("house","")).strip()
   key=cl+"|"+roll
   if VOTERS.get(key)!=house: return self.js({"error":"Demo voter not found. Use one of the listed test accounts and its house."},403)
   if key in state["voted"]: return self.js({"error":"This demo student has already voted."},409)
   picks=body.get("selections",{})
   if not isinstance(picks,dict): return self.js({"error":"Select a candidate in every category."},400)
   for pid,label,required in POSITIONS:
    p=next(p for p in state["positions"] if p["id"]==pid)
    c=next((c for c in p["candidates"] if c["id"]==picks.get(pid)),None)
    if not c or (required and c["house"]!=house): return self.js({"error":"Choose one valid candidate in every category. House roles must match your house."},400)
   for p in state["positions"]:
    c=next(c for c in p["candidates"] if c["id"]==picks[p["id"]]); c["votes"]+=1
   state["voted"].append(key); state["total_ballots"]+=1; save()
   return self.js({"ok":True,"message":"Demo vote submitted. Thank you!"})
  return self.js({"error":"Not found."},404)
SESS={}
def main():
 if not ADMIN_PASSWORD: raise SystemExit("ADMIN_PASSWORD must be set in Render environment variables.")
 save()
 ThreadingHTTPServer((HOST,PORT),App).serve_forever()
if __name__=="__main__": main()
