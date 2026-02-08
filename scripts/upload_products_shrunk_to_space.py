#!/usr/bin/env python3
"""Upload data/processed/products_shrunk.json to the HF Space.
Copies file to /tmp first so repo .gitignore cannot affect the upload."""
import shutil
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

REPO_ROOT = Path(__file__).resolve().parent.parent
FILE_PATH = REPO_ROOT / "data" / "processed" / "products_shrunk.json"
REPO_ID = "janusanb/gift-idea-gen"
PATH_IN_REPO = "data/processed/products_shrunk.json"

if not FILE_PATH.exists():
    print(f"Error: {FILE_PATH} not found")
    exit(1)

api = HfApi()
# Copy to a path outside the repo so .gitignore is not applied to the source
with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
    tmp_path = Path(tmp.name)
try:
    shutil.copy2(FILE_PATH, tmp_path)
    api.upload_file(
        path_or_fileobj=str(tmp_path),
        path_in_repo=PATH_IN_REPO,
        repo_id=REPO_ID,
        repo_type="space",
    )
    print("Uploaded", PATH_IN_REPO)
    files = api.list_repo_files(REPO_ID, repo_type="space")
    if PATH_IN_REPO in files:
        print("Verified: file exists on Space.")
    else:
        print("Warning: file not found in repo listing.")
except Exception as e:
    err = str(e).lower()
    if "403" in err and ("storage" in err or "1 gb" in err or "limit" in err):
        print("Error: Space storage limit reached (max 1 GB).")
        print("Free space by deleting files on the Space, or use a smaller products_shrunk.json (fewer products).")
    raise
finally:
    tmp_path.unlink(missing_ok=True)
