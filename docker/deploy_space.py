"""Sync a BuildVerse checkout to its Hugging Face Space.

Usage: HF_TOKEN=... python docker/deploy_space.py [checkout] [revision]
The token is read from the environment and never printed."""
import os, shutil, sys, tempfile
from pathlib import Path
from huggingface_hub import HfApi

space=os.environ.get('SPACE_ID','hxnterrr/buildverse')
src=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
revision=(sys.argv[2] if len(sys.argv)>2 else os.environ.get('GITHUB_SHA',''))[:12] or 'local'
skip=shutil.ignore_patterns('.git','.github','.cache','engines','node_modules','__pycache__','.DS_Store','docs','*.command')
with tempfile.TemporaryDirectory() as tmp:
    stage=Path(tmp)/'space'
    shutil.copytree(src,stage,ignore=skip)
    # The Space needs its own README with the Hugging Face front matter.
    shutil.copy(src/'docker/SPACE_README.md',stage/'README.md')
    api=HfApi(token=os.environ['HF_TOKEN'])
    api.create_repo(space,repo_type='space',space_sdk='docker',exist_ok=True)
    info=api.upload_folder(folder_path=stage,repo_id=space,repo_type='space',
        commit_message=f'Sync BuildVerse {revision}',delete_patterns=['*'])
    print('Uploaded',revision,'to',space)
