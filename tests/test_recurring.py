import unittest
from datetime import date, datetime, timedelta, timezone

from domain.recurring import find_candidates, shift_months

KYIV = timezone(timedelta(hours=3))
NOW = datetime(2026, 9, 29, 12, 0, tzinfo=KYIV)


def tx(when, description, amount):
    moment = datetime.strptime(when, "%Y-%m-%d %H:%M").replace(tzinfo=KYIV)
    return {"id": f"{when}|{description}|{amount}", "time": int(moment.timestamp()),
            "description": description, "amount": round(amount * 100)}


def same(description, amount, *whens):
    return [tx(when, description, amount) for when in whens]


def cafe_visits():
    day, out = date(2026, 7, 1), []
    while day <= date(2026, 9, 27):
        if day.weekday() in (1, 3, 5):
            out.append(tx(f"{day} 08:30", "Кав'ярня Зерно", -85.00))
        day += timedelta(days=1)
    return out


UTILITY_DATES = ("2026-07-08 10:08", "2026-08-10 15:39", "2026-09-09 21:51")

STATEMENT = [
    tx("2026-07-29 22:59", "OpenAI", -1080.84),
    tx("2026-08-30 00:01", "OpenAI", -1075.22),

    *same("Платіж RozetkaPay", -624.75, "2026-07-29 10:56", "2026-08-11 12:41"),
    *same("Щомісячний платіж RozetkaPay", -624.75,
          "2026-08-29 09:08", "2026-09-11 09:13", "2026-09-29 09:03"),

    *same("YouTube", -99.00, "2026-06-30 20:49", "2026-07-30 20:44", "2026-08-30 20:44"),
    tx("2026-07-13 21:38", "Claude", -1062.40),
    tx("2026-08-13 21:38", "Claude", -1060.15),
    tx("2026-09-13 21:38", "Claude", -1058.90),
    tx("2026-07-21 17:28", "Setanta", -371.20),
    tx("2026-08-21 17:28", "Setanta", -378.95),
    tx("2026-09-21 17:29", "Setanta", -374.10),

    tx("2026-07-10 20:45", "Квартплата", -1890.00),
    tx("2026-08-04 00:18", "Квартплата", -940.50),
    tx("2026-09-07 09:13", "Квартплата", -951.20),
    tx("2026-07-01 18:22", "Yasno", -812.40),
    tx("2026-08-04 00:17", "Yasno", -768.00),
    tx("2026-09-02 19:51", "Yasno", -795.60),
    tx(UTILITY_DATES[0], "Холодна вода", -150.00),
    tx(UTILITY_DATES[1], "Холодна вода", -150.00),
    tx(UTILITY_DATES[2], "Холодна вода", -205.40),
    *same("Опалення (абонентська плата)", -41.00, *UTILITY_DATES),
    tx(UTILITY_DATES[0], "Опалення", -55.10),
    tx(UTILITY_DATES[1], "Опалення", -140.30),
    tx(UTILITY_DATES[2], "Опалення", -88.00),
    *same("Київстар\n+380000000000", -350.00,
          "2026-07-14 09:00", "2026-08-11 09:00", "2026-09-08 09:04"),
    *same("Домофон", -60.00, "2026-07-10 20:45", "2026-08-04 00:18"),

    *same("Ліфт", -48.00, "2026-07-08 10:12", "2026-09-09 21:52"),
    *same("Барбершоп", -800.00, "2026-08-14 14:21", "2026-09-19 20:20"),
    *same("Зарплата", 45000.00, "2026-07-05 10:00", "2026-08-05 10:00", "2026-09-05 10:00"),

    tx("2026-06-30 11:21", "Експрес Маркет box", -52.00),
    tx("2026-07-01 17:45", "Експрес Маркет box", -170.00),
    tx("2026-07-03 11:42", "Експрес Маркет box", -95.00),
    tx("2026-07-14 19:09", "Експрес Маркет box", -189.00),
    tx("2026-07-15 19:04", "Експрес Маркет box", -189.00),
    tx("2026-07-16 11:17", "Експрес Маркет box", -152.00),
    tx("2026-07-18 13:47", "Експрес Маркет box", -74.50),
    tx("2026-07-22 18:19", "Експрес Маркет box", -196.50),
    tx("2026-07-22 21:20", "Експрес Маркет box", -64.90),
    tx("2026-07-24 16:20", "Експрес Маркет box", -141.00),
    tx("2026-07-31 16:47", "Експрес Маркет box", -125.40),
    tx("2026-08-05 14:28", "Експрес Маркет box", -125.40),
    tx("2026-08-07 14:29", "Експрес Маркет box", -161.10),
    tx("2026-08-10 18:23", "Експрес Маркет box", -111.20),
    tx("2026-08-24 14:21", "Експрес Маркет box", -135.80),
    tx("2026-08-25 16:53", "Експрес Маркет box", -135.80),
    tx("2026-09-04 13:05", "Експрес Маркет box", -201.10),
    tx("2026-09-05 15:59", "Експрес Маркет box", -201.10),
    tx("2026-09-08 14:42", "Експрес Маркет box", -210.10),
    tx("2026-09-09 17:17", "Експрес Маркет box", -210.10),
    tx("2026-09-11 16:27", "Експрес Маркет box", -210.10),
    tx("2026-09-14 15:46", "Експрес Маркет box", -145.80),
    tx("2026-09-16 11:32", "Експрес Маркет box", -136.20),
    tx("2026-09-17 11:24", "Експрес Маркет box", -99.20),
    tx("2026-09-21 11:41", "Експрес Маркет box", -141.80),
    tx("2026-09-23 14:14", "Експрес Маркет box", -204.30),
    tx("2026-09-24 17:56", "Експрес Маркет box", -221.10),
    tx("2026-09-25 17:59", "Експрес Маркет box", -77.90),
    tx("2026-09-25 21:18", "Експрес Маркет box", -213.30),
    tx("2026-09-26 11:58", "Експрес Маркет box", -77.90),
    tx("2026-09-28 18:32", "Експрес Маркет box", -141.20),

    tx("2026-07-08 10:52", "AliExpress", -305.20),
    tx("2026-07-27 11:02", "AliExpress", -129.90),
    tx("2026-08-11 13:39", "AliExpress", -340.00),
    tx("2026-08-21 18:05", "AliExpress", -198.30),
    tx("2026-08-23 13:26", "AliExpress", -842.10),
    tx("2026-08-23 21:27", "AliExpress", -202.70),
    tx("2026-09-03 13:11", "AliExpress", -610.40),
    tx("2026-09-25 14:32", "AliExpress", -1712.00),
    tx("2026-09-27 20:02", "AliExpress", -208.40),

    *cafe_visits(),
]


def dates(candidate):
    return [o["date"] for o in candidate["occurrences"]]


class RealStatementCasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.candidates = find_candidates(STATEMENT, NOW)

    def labeled(self, label):
        return [c for c in self.candidates if c["label"] == label]

    def one(self, label):
        found = self.labeled(label)
        self.assertEqual(len(found), 1, f"{label}: {found}")
        return found[0]

    def test_openai_across_midnight_is_one_series_with_floating_amount(self):
        c = self.one("OpenAI")
        self.assertEqual(dates(c), ["2026-07-29 22:59", "2026-08-30 00:01"])
        self.assertEqual(c["day_range"], [29, 30])
        self.assertTrue(c["amount_varies"])
        self.assertFalse(c["floating"])
        self.assertEqual(c["next_expected"], "2026-09-30 00:01")

    def test_rozetkapay_two_parallel_series_survive_description_change(self):
        series = {c["day_of_month"]: c for c in self.labeled("Щомісячний платіж RozetkaPay")}
        self.assertEqual(sorted(series), [11, 29])
        self.assertEqual(dates(series[29]),
                         ["2026-07-29 10:56", "2026-08-29 09:08", "2026-09-29 09:03"])
        self.assertEqual(dates(series[11]), ["2026-08-11 12:41", "2026-09-11 09:13"])
        for c in series.values():
            self.assertEqual(c["typical_amount_minor"], -62475)
            self.assertFalse(c["amount_varies"])
            self.assertFalse(c["floating"])
        self.assertEqual(self.labeled("Платіж RozetkaPay"), [])

    def test_clean_monthly_subscriptions(self):
        expected = {"YouTube": (30, "2026-09-30 20:44", False),
                    "Claude": (13, "2026-10-13 21:38", True),
                    "Setanta": (21, "2026-10-21 17:29", True)}
        for label, (day, next_expected, varies) in expected.items():
            with self.subTest(label):
                c = self.one(label)
                self.assertEqual(c["day_of_month"], day)
                self.assertEqual(c["next_expected"], next_expected)
                self.assertEqual(c["amount_varies"], varies)
                self.assertFalse(c["floating"])
                self.assertEqual(c["confidence"], "high")

    def test_bills_with_drifting_date_are_floating_without_forecast(self):
        for label in ["Квартплата", "Yasno", "Холодна вода", "Опалення",
                      "Опалення (абонентська плата)", "Київстар +380000000000"]:
            with self.subTest(label):
                c = self.one(label)
                self.assertTrue(c["floating"])
                self.assertIsNone(c["next_expected"])
                self.assertIsNone(c["day_of_month"])
                self.assertEqual(len(c["occurrences"]), 3)
                self.assertFalse(c["missed"])

    def test_frequent_purchases_are_not_candidates(self):
        labels = {c["label"] for c in self.candidates}
        self.assertFalse(labels & {"Експрес Маркет box", "AliExpress", "Кав'ярня Зерно"})

    def test_payment_already_made_today_is_forecast_for_next_month(self):
        today = [c for c in self.candidates if c["paid_today"]]
        self.assertEqual(len(today), 1)
        self.assertEqual(today[0]["label"], "Щомісячний платіж RozetkaPay")
        self.assertEqual(today[0]["next_expected"], "2026-10-29 09:03")

    def test_income_and_irregular_gaps_are_ignored(self):
        labels = {c["label"] for c in self.candidates}
        self.assertFalse(labels & {"Зарплата", "Ліфт", "Барбершоп"})

    def test_series_that_stopped_is_marked_missed_and_goes_last(self):
        c = self.one("Домофон")
        self.assertTrue(c["missed"])
        self.assertEqual(c["confidence"], "low")
        self.assertIs(self.candidates[-1], c)

    def test_nearest_fixed_payment_comes_first(self):
        self.assertEqual([c["label"] for c in self.candidates[:2]], ["OpenAI", "YouTube"])


class MonthEndTest(unittest.TestCase):
    def test_day_31_series_clamps_to_short_month_and_restores(self):
        charges = same("Hosting", -500.00, "2026-05-31 03:00", "2026-06-30 03:00",
                       "2026-07-31 03:00", "2026-08-31 03:00")
        [c] = find_candidates(charges, datetime(2026, 9, 15, tzinfo=KYIV))
        self.assertEqual(c["day_of_month"], 31)
        self.assertEqual(c["next_expected"], "2026-09-30 03:00")

        charges.append(tx("2026-09-30 03:00", "Hosting", -500.00))
        [c] = find_candidates(charges, datetime(2026, 10, 2, tzinfo=KYIV))
        self.assertEqual(c["next_expected"], "2026-10-31 03:00")

    def test_midnight_shift_over_month_end_stays_one_series(self):
        charges = [tx("2026-07-31 23:50", "VPN", -120.00),
                   tx("2026-08-31 23:55", "VPN", -121.30),
                   tx("2026-10-01 00:03", "VPN", -119.80)]
        [c] = find_candidates(charges, datetime(2026, 10, 5, tzinfo=KYIV))
        self.assertEqual(len(c["occurrences"]), 3)
        self.assertFalse(c["floating"])


class ShiftMonthsTest(unittest.TestCase):
    def test_clamps_to_month_length(self):
        self.assertEqual(shift_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(shift_months(date(2024, 1, 31), 1), date(2024, 2, 29))
        self.assertEqual(shift_months(date(2026, 3, 31), -1), date(2026, 2, 28))
        self.assertEqual(shift_months(date(2026, 1, 15), -3), date(2025, 10, 15))
        self.assertEqual(shift_months(date(2026, 2, 28), 1, day=31), date(2026, 3, 31))


if __name__ == "__main__":
    unittest.main()
