"""Create an editable copy of the synthetic demo, then start the local workbench."""
from datetime import datetime
from pathlib import Path
import shutil

from xiumi_typesetter.server import serve

root = Path(__file__).resolve().parents[1]
workspace = root / 'workspaces' / ('demo-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
workspace.parent.mkdir(parents=True, exist_ok=True)
shutil.copytree(str(root / 'examples/demo'), str(workspace))
print('示例副本：' + str(workspace), flush=True)
serve(workspace)
