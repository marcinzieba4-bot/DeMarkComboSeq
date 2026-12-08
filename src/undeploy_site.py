"""Take Sector Exhaustion Breadth off the ZembiHF site: front-page card, Strategies tab/card/content,
desk feed entry and the two report pages.  Every changed or deleted file is backed up first under
veerock-site/backups/<UTC>-.  InsideSPX Momentum is not put back.   python3 src/undeploy_site.py [--dry-run]
"""
import json, re, sys, time
from datetime import datetime, timezone
import deploy_site as d


def main():
    dry = "--dry-run" in sys.argv
    s3 = d.session().client("s3")
    get = lambda k: s3.get_object(Bucket=d.BUCKET, Key=d.ROOT + k)["Body"].read().decode("utf-8")  # noqa: E731
    st = d.drop_tab(get("strategies/index.html"), d.ID)
    st = re.sub(r'\n// SectorExhaustionBreadth-begin.*?// SectorExhaustionBreadth-end', "", st, flags=re.S)
    home, had = d.drop_card(get("index.html"), d.ID)
    n = home.count("sd-pfval-") // 2
    words = {4: "Four", 5: "Five", 6: "Six", 7: "Seven"}
    home = re.sub(r"\b(Four|Five|Six|Seven) systematic strategies", words[n] + " systematic strategies", home)
    feed = json.loads(get("data/strategy_desk.json")); feed["strategies"].pop(d.ID, None)
    for name, body in (("strategies", st), ("home", home)):
        assert d.ID not in body and d.NAME not in body and "SectorExhaustionBreadth" not in body, name
    changes = {"strategies/index.html": (st, "text/html"), "index.html": (home, "text/html"),
               "data/strategy_desk.json": (json.dumps(feed, indent=1, ensure_ascii=False), "application/json")}
    pages = [o["Key"] for o in s3.list_objects_v2(Bucket=d.BUCKET, Prefix=d.ROOT + "Strategies/SectorExhaustionBreadth/").get("Contents", [])]
    print("cards left on the front page:", n, "| pages to delete:", pages)
    if dry:
        return
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bk = lambda key: s3.copy_object(Bucket=d.BUCKET, CopySource={"Bucket": d.BUCKET, "Key": key},  # noqa: E731
                                    Key=f"veerock-site/backups/{ts}-{key.replace('/', '-')}")
    for k, (body, ctype) in changes.items():
        bk(d.ROOT + k)
        s3.put_object(Bucket=d.BUCKET, Key=d.ROOT + k, Body=body.encode("utf-8"), ContentType=ctype + ("; charset=utf-8" if ctype == "text/html" else ""),
                      CacheControl="public, max-age=60, must-revalidate")
        print("updated", k)
    for key in pages:
        bk(key); s3.delete_object(Bucket=d.BUCKET, Key=key); print("deleted", key)
    paths = ["/", "/index.html", "/strategies/*", "/Strategies/SectorExhaustionBreadth/*", "/data/strategy_desk.json"]
    inv = d.session().client("cloudfront").create_invalidation(DistributionId=d.DIST, InvalidationBatch={
        "Paths": {"Quantity": len(paths), "Items": paths}, "CallerReference": f"seb-remove-{ts}-{time.time()}"})
    print("invalidation", inv["Invalidation"]["Id"], "| backups prefix", f"veerock-site/backups/{ts}-")


if __name__ == "__main__":
    main()
