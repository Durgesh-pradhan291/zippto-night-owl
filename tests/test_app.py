from pathlib import Path
from streamlit.testing.v1 import AppTest
APP = str(Path(__file__).resolve().parents[1] / "app.py")
at = AppTest.from_file(APP, default_timeout=60).run()
m = lambda: {x.label: x.value for x in at.metric}
assert not at.exception, at.exception
assert m()["Orders"] == "173,726", m()
at.multiselect(key="hour_band").set_value(["00-04 Night"]).run()
assert not at.exception
assert (m()["Orders"], m()["Margin / order"], m()["Repeat rate"], m()["On-time"]) == ("29,343", "₹-21.52", "85.7%", "80.3%"), m()
at.multiselect(key="city").set_value(["Hyderabad"]).run()
assert m()["Margin / order"] == "₹-52.14", m()
at.slider(key="week").set_value((1, 8)).run()
assert not at.exception and at.warning, "night before launch should be empty"
print("DASHBOARD CHECKS PASSED")
