import json,urllib.request,sys
d=json.loads(urllib.request.urlopen("https://maruti-voice-agent-web.vercel.app/api/data?fresh=1",timeout=60).read())
for c in d["calls"][-3:]:
    print("CALL",c["call"],c["ended_at"])
    for t in c["turns"]:
        t=dict(t); 
        if "output" in t: t["output"]=t["output"][:80]
        if "text" in t: t["text"]=t["text"][:90]
        print(json.dumps(t,ensure_ascii=False))
