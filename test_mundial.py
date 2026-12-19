import os
import tempfile
import unittest

from mundial import fetch_graphql, normalize_graphql_offer, normalize_site_offer, parse_price, write_rows


class ParsePriceTest(unittest.TestCase):
    def test_converts_currency_with_thousands_and_centavos(self):
        self.assertEqual(parse_price("R$\u00a01.234,56"), 1234.56)

    def test_returns_none_for_missing_price(self):
        self.assertIsNone(parse_price(None))


class NormalizeSiteOfferTest(unittest.TestCase):
    def test_maps_product_name_price_and_source(self):
        offer = {
            "price": "R$\u00a04,99",
            "oldPrice": "R$\u00a09,98",
            "measureUnit": "UN",
            "category": {"name": "Mundial Total"},
            "product": {
                "sku": "074017",
                "customName": "Drink",
                "customBrand": "JACK DANIEL'S",
                "customWeight": "Lata 269ml",
                "description": "Drink JACK DANIEL'S Coca-Cola Lata 269ml",
            },
        }

        row = normalize_site_offer(offer)

        self.assertEqual(row["cod"], "074017")
        self.assertEqual(row["produto"], "Drink")
        self.assertEqual(row["preco"], 4.99)
        self.assertEqual(row["preco_original"], 9.98)
        self.assertEqual(row["unidade"], "UN")
        self.assertEqual(row["loja"], "Site")
        self.assertEqual(row["marca"], "JACK DANIEL'S")
        self.assertEqual(row["fonte"], "Mundial-site")


class NormalizeGraphqlOfferTest(unittest.TestCase):
    def test_maps_store_ean_and_brand(self):
        offer = {
            "price": "R$\u00a07,98",
            "oldPrice": "R$\u00a010,99",
            "measureUnit": "UN",
            "store": {"name": "Praça da Bandeira"},
            "product": {
                "sku": "73966",
                "name": "CHOCOLATE LACTA BRANCO 104G",
                "ean": "7622202288937",
                "brand": {"name": "LACTA"},
            },
        }

        row = normalize_graphql_offer(offer, "MundialTotal-app")

        self.assertEqual(row["loja"], "Praça da Bandeira")
        self.assertEqual(row["ean"], "7622202288937")
        self.assertEqual(row["marca"], "LACTA")
        self.assertEqual(row["fonte"], "MundialTotal-app")


class FetchGraphqlTest(unittest.TestCase):
    def test_requests_all_offers_in_a_single_page(self):
        offers = [
            {"price": "R$\u00a01,00", "product": {"sku": "1", "name": "A"}},
            {"price": "R$\u00a02,00", "product": {"sku": "2", "name": "B"}},
        ]

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"data": {"offers": offers}}

        class FakeSession:
            def post(self, url, json=None, timeout=None):
                self.payload = json
                return FakeResponse()

        session = FakeSession()
        rows = fetch_graphql(session, "https://example.test/graphql", "internal", "Mundial-api")

        self.assertEqual(session.payload["variables"]["limit"], 5000)
        self.assertEqual(len(rows), 2)


class WriteRowsTest(unittest.TestCase):
    def test_creates_header_then_appends_without_duplicating_it(self):
        row = {
            "cod": "074017",
            "produto": "Drink",
            "preco": 4.99,
            "preco_original": 9.98,
            "unidade": "UN",
            "loja": "Site",
            "marca": "JACK DANIEL'S",
            "ean": "",
            "fonte": "Mundial-site",
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "mundial_202612.txt")
            write_rows(path, [row])
            write_rows(path, [row])

            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()

        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("data;cod;produto;preco;preco_original"))
        self.assertIn(";074017;Drink;4.99;9.98;UN;", lines[1])


if __name__ == "__main__":
    unittest.main()
