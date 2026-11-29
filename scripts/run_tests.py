"""Run actual MySQL tests and export per-case results, including failures and skipped cases."""
import os
import sys
import json
import unittest
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.test_settings'
sys.stdout.reconfigure(encoding='utf-8')
import django
django.setup()
from django.test.runner import DiscoverRunner


class RecordedResult(unittest.TextTestResult):
    records = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records.append({'id': test.id(), 'status': 'PASS', 'detail': 'Kết quả đúng như assertions trong test.'})

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.records.append({'id': test.id(), 'status': 'FAIL', 'detail': self._exc_info_to_string(error, test)})

    def addError(self, test, error):
        super().addError(test, error)
        self.records.append({'id': test.id(), 'status': 'ERROR', 'detail': self._exc_info_to_string(error, test)})

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.records.append({'id': test.id(), 'status': 'SKIP', 'detail': reason})


class RecordedRunner(DiscoverRunner):
    def get_resultclass(self):
        return RecordedResult


if __name__ == '__main__':
    failure_count = RecordedRunner(verbosity=1, interactive=False).run_tests(['tests'])
    records = RecordedResult.records
    report = {'timestamp': datetime.now().isoformat(), 'backend': 'MySQL 8.0.44', 'python': sys.version.split()[0],
        'django': django.get_version(), 'total': len(records), 'failed': failure_count, 'cases': records}
    (ROOT / 'docs/TEST_RESULTS.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# Kiểm thử thực tế', '', f"Chạy lúc: {report['timestamp']}. Python {report['python']}, Django {report['django']}, MySQL 8.0.44.", '',
        f"Đã thực thi {len(records)} test; {sum(r['status'] == 'PASS' for r in records)} PASS; {failure_count} lỗi/thất bại.", '',
        'Mỗi test dùng database `test_foodiehome_db` riêng. Tiền điều kiện được tạo bởi `tests/base.py`; không dùng SQLite.', '',
        'Bước chạy: `.venv\\Scripts\\python.exe scripts\\run_tests.py`. Mục tiêu và các bước chi tiết được thể hiện bởi tên test và mã nguồn tương ứng.', '',
        '| Mã | Tên test / mục tiêu | Kết quả thực tế | Trạng thái |', '|---|---|---|---|']
    for index, record in enumerate(records, 1):
        name = record['id'].split('.')[-1].removeprefix('test_').replace('_', ' ')
        lines.append(f"| TC-{index:03} | `{record['id']}` — {name} | {'Đúng kết quả assertions' if record['status'] == 'PASS' else record['detail'].splitlines()[-1]} | {record['status']} |")
    lines += ['', 'Các test đồng thời dùng các kết nối MySQL độc lập và barrier; chạy hai yêu cầu thật song song, không chỉ kiểm tra tuần tự.', '',
        'Kiểm thử trình duyệt được ghi riêng trong `UI_TEST_RESULTS.json` và `E2E_RESULTS.json`. Không gán PASS cho kịch bản chưa thực thi.']
    (ROOT / 'docs/TEST_CASES.md').write_text('\n'.join(lines), encoding='utf-8')
    sys.exit(bool(failure_count))
