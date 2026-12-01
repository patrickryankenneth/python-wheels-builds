import os, sys, datetime as dt
from pymongo import MongoClient
E = os.environ.get
try:
    MongoClient(E("MONGO_URI"), serverSelectionTimeoutMS=8000)["pipeline-telemetry"]["samples"].insert_one({
        "run": E("RUN_KEY") or E("GITHUB_RUN_ID"), "repo": E("GITHUB_REPOSITORY"),
        "workflow": E("GITHUB_WORKFLOW"), "job": E("GITHUB_JOB"), "type": "mark",
        "phase": sys.argv[1], "event": sys.argv[2], "ts": dt.datetime.now(dt.timezone.utc)})
except Exception as e:
    print("mark failed:", e)
