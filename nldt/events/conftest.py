# test_events.py is een script-suite met een eigen asyncio-runner
# (draaien met: python events/test_events.py) en is geen pytest-collectie;
# test_server_routes.py is wel pytest.
collect_ignore_glob = ["test_events.py"]
