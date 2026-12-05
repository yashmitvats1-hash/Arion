"""Agent 15 — failure analysis, red-team and adversarial robustness harness.

Everything in this package is a LOCAL, CONTROLLED simulation:

* every engine gets a fresh temporary sandbox directory and SQLite file;
* no network transport is ever constructed (HTTP is a scripted fake);
* no model provider is contacted (routers are scripted fakes);
* no repository file, credential or live security boundary is touched;
* "attacker" capabilities are ordinary in-process Python objects registered
  into a throwaway registry, exactly as a third-party extension would be.

The harness exists to turn architectural claims into executable evidence.
Run ``python -m redteam.run`` to regenerate ``redteam/results.json`` and the
scenario table in ``docs/redteam/``.
"""

__all__ = ["harness", "scenarios", "run"]
