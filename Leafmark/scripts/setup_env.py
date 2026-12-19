"""Create local secrets once; never overwrite an existing environment."""
import base64
import os
import secrets
from pathlib import Path

root=Path(__file__).resolve().parents[1]
target=root/".env"
if target.exists():
    print(".env already exists; keeping your settings.")
else:
    values=iter([secrets.token_hex(24),secrets.token_hex(24),base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()])
    content=root.joinpath(".env.example").read_text()
    for value in values:
        content=content.replace("GENERATE_ME",value,1)
    with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f:
        f.write(content)
    print("Created .env with fresh passwords and an encryption key. Keep it private.")
