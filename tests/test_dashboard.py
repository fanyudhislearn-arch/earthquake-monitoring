import unittest
from unittest.mock import patch, MagicMock

import pandas as pd
from streamlit.testing.v1 import AppTest

from earthquake_monitoring import database as db


def sample(scope):
    time = pd.Timestamp("2026-01-10 11:00", tz="UTC")
    events = pd.DataFrame({
        "id": list("abcd"), "magnitude": [5.5, 4.4, 3.5, 2.2],
        "place": ["Bali [N]", "Chile", "Japan", None],
        "event_time": pd.date_range(end=time, periods=4)[::-1],
        "latitude": [-8, -30, 35, 50], "longitude": [115, -70, 140, 12],
        "magnitude_category": ["Strong", "Moderate", "Light", "Minor"],
        "depth_category": ["Unknown", "Deep", "Intermediate", "Shallow"],
        "depth_km": [None, 400, 70, 5], "tsunami": [1, 0, 0, 0],
        "updated_at": time, "event_type": "earthquake",
    })
    batch = events.iloc[:3]
    def summary(key):
        result = batch.groupby(key).magnitude.agg(total_events="size", average_magnitude="mean")
        if key == "magnitude_category":
            result["maximum_magnitude"] = result.average_magnitude
            result["average_depth_km"] = batch.groupby(key).depth_km.mean()
        return result.assign(generated_at=time).reset_index()
    return (batch if scope == "Latest Batch" else events,
            summary("magnitude_category"), summary("depth_category"))


class DashboardTests(unittest.TestCase):
    @patch.object(db, "load_data", side_effect=sample)
    def test_interactions(self, loader):
        app = AppTest.from_file("../app.py", default_timeout=15).run()
        self.assertFalse(app.exception)
        self.assertEqual([m.value for m in app.metric], ["3", "4.47", "5.50", "1"])
        self.assertEqual(len(app.get("plotly_chart")), 4)
        app.radio[0].set_value("All History").run()
        self.assertEqual(app.metric[0].value, "4")
        app.slider[0].set_value(3.5).run()
        self.assertEqual(app.metric[0].value, "3")
        app.multiselect[0].set_value(["Moderate", "Strong"]).run()
        self.assertEqual(app.metric[0].value, "2")
        app.multiselect[1].set_value(["Unknown"]).run()
        self.assertEqual(len(app.get("plotly_chart")), 3)
        app.text_input[0].set_value("bALI [").run()
        self.assertEqual(app.dataframe[0].value.ID.tolist(), ["a"])
        self.assertEqual(len(app.dataframe[1].value), 3)
        app.text_input[0].set_value("zzz").run()
        self.assertFalse(app.metric)
        app.button[1].click().run()
        self.assertEqual(app.metric[0].value, "3")
        self.assertFalse(app.exception)

    @patch.object(db, "load_data", side_effect=RuntimeError("private detail"))
    def test_failure(self, loader):
        app = AppTest.from_file("../app.py").run()
        self.assertNotIn("private detail", app.error[0].value)
        self.assertFalse(app.metric)

    @patch.object(db, "load_data", return_value=tuple(f.iloc[:0] for f in sample("Latest Batch")))
    def test_empty(self, loader):
        app = AppTest.from_file("../app.py").run()
        self.assertTrue(app.info)
        self.assertFalse(app.exception)

    def test_queries(self):
        for scope in ["Latest Batch", "All History"]:
            with patch.object(db, "engine", MagicMock()), patch.object(
                pd, "read_sql_query", side_effect=sample(scope)
            ) as read:
                db.load_data.clear()
                db.load_data(scope)
                queries = [str(call.args[0]).strip() for call in read.call_args_list]
                self.assertTrue(all(sql.startswith("SELECT") for sql in queries))
                self.assertEqual("MAX(generated_at)" in queries[0], scope == "Latest Batch")
                db.load_data(scope)
                self.assertEqual(read.call_count, 3)
                db.load_data.clear()

    def test_ssl_and_timeout(self):
        from sqlalchemy.engine import URL
        options = {"sslmode": "require", "channel_binding": "require"}
        url = URL.create("postgresql", host="example.invalid", query=options)
        with patch.object(db.st, "secrets", {"NEON_DATABASE_URL": url}), patch.object(
            db, "create_engine"
        ) as create:
            db.engine.clear()
            db.engine()
            target = create.call_args.args[0]
            self.assertEqual(target.drivername, "postgresql+psycopg2")
            self.assertEqual(dict(target.query), options)
            self.assertEqual(create.call_args.kwargs["connect_args"]["connect_timeout"], 10)
            db.engine.clear()

    def test_unknown_option(self):
        def snapshot(scope):
            events, mag, depth = sample(scope)
            if scope == "Latest Batch":
                events = events.iloc[1:]
            return events, mag, depth

        with patch.object(db, "load_data", side_effect=snapshot):
            app = AppTest.from_file("../app.py").run()
            self.assertNotIn("Unknown", app.multiselect[1].options)
            app.radio[0].set_value("All History").run()
            self.assertEqual(app.metric[0].value, "4")
            app.button[1].click().run()
            self.assertEqual(app.metric[0].value, "2")
            self.assertFalse(app.exception)
