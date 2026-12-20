"""Fetch a small reproducible corpus from Wikimedia Commons with license metadata."""
import json,time
from pathlib import Path
import httpx
from PIL import Image
from io import BytesIO

ROOT=Path(__file__).resolve().parents[1]/"dataset"
API="https://commons.wikimedia.org/w/api.php"
QUERIES={"fox":"red fox animal portrait","wolf":"gray wolf animal portrait","dog":"domestic dog animal portrait","bear":"brown bear animal portrait","deer":"red deer animal portrait"}
OK_LICENSES=("cc0","public domain","cc by 4.0","cc by-sa 4.0","cc by 3.0","cc by-sa 3.0")
HEADERS={"User-Agent":"FlyRankImageRelevanceCapstone/1.0 (educational corpus; contact: project maintainer)"}

def text(meta,key): return str(meta.get(key,{}).get("value","")).replace("<br />","; ").replace("<p>"," ").replace("</p>"," ").strip()

def main():
    image_dir=ROOT/"images"; image_dir.mkdir(parents=True,exist_ok=True); manifest=[]
    with httpx.Client(headers=HEADERS,timeout=30,follow_redirects=True) as client:
        for category,query in QUERIES.items():
            params={"action":"query","generator":"search","gsrsearch":f"filetype:bitmap {query}","gsrnamespace":6,"gsrlimit":30,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":900,"format":"json"}
            response=client.get(API,params=params); response.raise_for_status(); pages=response.json().get("query",{}).get("pages",{})
            kept=0
            for page in sorted(pages.values(),key=lambda p:p.get("title","")):
                info=page.get("imageinfo",[{}])[0]; meta=info.get("extmetadata",{}); license_=text(meta,"LicenseShortName")
                if not any(x in license_.lower() for x in OK_LICENSES): continue
                url=info.get("thumburl") or info.get("url")
                if not url: continue
                try:
                    img_response=client.get(url); img_response.raise_for_status(); image=Image.open(BytesIO(img_response.content)).convert("RGB")
                    image.thumbnail((720,720)); filename=f"{category}-{kept+1:02}.jpg"; image.save(image_dir/filename,"JPEG",quality=82,optimize=True)
                except Exception as exc: print(f"skip {page.get('title')}: {type(exc).__name__}"); continue
                attribution=text(meta,"Artist") or page.get("title","Wikimedia Commons contributor")
                manifest.append({"id":f"{category}-{kept+1:02}","path":f"images/{filename}","source_url":info.get("descriptionurl",info.get("url")),"license":license_,"attribution":attribution[:300],"category":category})
                kept+=1
                if kept>=10: break
                time.sleep(.15)
            print(f"{category}: {kept}/10 downloaded")
    ROOT.joinpath("manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    if len(manifest)<40: raise SystemExit(f"Only {len(manifest)} compliant images found; add more from licensed sources before running the capstone")
    print(f"Wrote {len(manifest)} images and per-image license/attribution to {ROOT/'manifest.json'}")

if __name__=="__main__": main()
