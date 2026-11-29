import os
import sys
import json
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.test_settings'
# Playwright's synchronous API keeps a private event loop in this test thread.
# ORM calls are sequential; this override is confined to this isolated test process.
os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = 'true'
sys.stdout.reconfigure(encoding='utf-8')
import django
django.setup()
from scripts.run_tests import RecordedRunner, RecordedResult

if __name__ == '__main__':
    failed = RecordedRunner(verbosity=2, interactive=False).run_tests(['tests.browser_cases'])
    (ROOT / 'docs/E2E_RESULTS.json').write_text(json.dumps({'timestamp': datetime.now().isoformat(), 'failed': failed,
        'cases': RecordedResult.records}, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.exit(bool(failed))
