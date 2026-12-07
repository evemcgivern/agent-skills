import multiprocessing
import sys
import tempfile
import time
import traceback
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import fogfile  # noqa: E402


def writer(path, number):
    # On a loaded machine a writer can queue longer than a user would wait. This
    # test is about lost writes; test_fogfile.py covers the time limit.
    fogfile.LOCK_WAIT_S = 240
    try:
        for n in range(100):
            item = fogfile.Item("idea", f"idea {number}-{n}", "Open",
                                {"project": "p", "added": "2026-12-05"}, "", None)
            fogfile.locked_update(Path(path), lambda doc: doc.add(item), "idea")
    except BaseException:
        Path(f"{path}.writer{number}.err").write_text(traceback.format_exc(), "utf-8")
        raise


class ConcurrencyTests(unittest.TestCase):
    def test_ten_processes_hundred_ideas_each(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ideas.md"
            workers = [multiprocessing.Process(target=writer, args=(str(path), i))
                       for i in range(10)]
            for worker in workers:
                worker.start()
            deadline = time.monotonic() + 300
            for worker in workers:
                worker.join(max(0, deadline - time.monotonic()))
            codes = [w.exitcode for w in workers]
            for worker in workers:
                if worker.exitcode is None:
                    worker.terminate()
                    worker.join()
            errors = "".join(p.read_text("utf-8") for p in Path(tmp).glob("*.err"))
            self.assertEqual(codes, [0] * 10, errors)
            items = fogfile.parse(path.read_text("utf-8"), "idea").items("Open")
            self.assertEqual(len(items), 1000)
            self.assertEqual(len({i.text for i in items}), 1000)
            self.assertEqual(len({i.id for i in items}), 1000)


if __name__ == "__main__":
    unittest.main()
