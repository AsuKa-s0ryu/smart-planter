from protocol.frame import Status, StreamParser
from tools.simulator import SCENARIOS, Simulator, load_traces


def test_all_presets_are_demo_and_follow_checked_controller_traces():
    assert len(SCENARIOS) >= 20
    traces = load_traces()
    assert traces["source_sha256"] == "74de623f86c69a615d6d41f246b95333ed6ef239b10f691cd8934bfb32e8f992"
    for key in SCENARIOS:
        parser = StreamParser(demo=True)
        simulator = Simulator(key)
        data = simulator.next_batch()
        packets = parser.feed(data)
        if key in ("offline", "wrong_product"):
            assert not packets
            continue
        assert packets
        assert all(p.demo for p in packets)
        sample = next(p.record for p in packets if isinstance(p.record, Status))
        if sample.pump:
            assert sample.temp_ok and sample.soil_ok and sample.warm_ready
            assert sample.temp_mode != 1 and not sample.retry_lock and not sample.setup


def test_scenario_truths_and_finite_pump_deadline():
    def first(name):
        packets = StreamParser(demo=True).feed(Simulator(name).next_batch())
        return next(p.record for p in packets if isinstance(p.record, Status))
    assert first("low").temp_mode == 1
    assert first("high_watering").temp_mode == 2 and first("high_watering").pump
    assert first("third_wait").attempts == 3 and not first("third_wait").retry_lock
    assert first("limit").retry_lock
    assert first("mute").mute_left and first("mute").temp_mode == 1
    sim = Simulator("manual")
    parser = StreamParser(demo=True)
    samples = [p.record for _ in range(8) for p in parser.feed(sim.next_batch()) if isinstance(p.record, Status)]
    assert samples[0].pump
    assert not samples[5].pump
