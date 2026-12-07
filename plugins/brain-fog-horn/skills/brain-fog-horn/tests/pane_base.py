"""Set-up for the pane tests: nothing may start a terminal, window,
notification or sound."""

import importlib
import subprocess
import types
from unittest import mock

import focus_base

LAUNCHERS = ("opener", "notify")  # the modules that start programs


class NoLaunch(focus_base.Base):
    def setUp(self):
        super().setUp()
        for name in LAUNCHERS:
            if (focus_base.SCRIPTS / f"{name}.py").exists():
                self.block(importlib.import_module(name))

    def block(self, module):
        """Give the module its own `subprocess` whose Popen and run fail the test.
        The real module stays, for `self.fog` and `self.hook`."""
        started = []

        def stub(*args, **kwargs):
            started.append(args)
            raise AssertionError(f"a test tried to start a program: {args}")

        fake = types.SimpleNamespace(**vars(subprocess))
        fake.Popen = fake.run = stub
        patch = mock.patch.object(module, "subprocess", fake, create=True)
        patch.start()
        self.addCleanup(patch.stop)
        # The code under test may catch the error, so look again at the end.
        self.addCleanup(lambda: self.assertEqual(started, [], "a program was started"))
