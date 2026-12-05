import unittest
from pathlib import Path

import bot

from bubbot.frame_data import ggst_frame_data
from bubbot.utils.text_utils import normalize_query_terms


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_WORKBOOKS = ("GGST Frame Data.ods", "FAT - SF6 Frame Data.ods")


@unittest.skipUnless(all((ROOT / name).exists() for name in REQUIRED_WORKBOOKS), "local frame-data workbooks required")
class AliasAndDescriptionQueries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ggst_frame_data.load_frame_data():
            raise RuntimeError("Failed to load GGST frame data")
        bot.load_frame_data()
        if not bot.FRAME_DATA:
            raise RuntimeError("Failed to load SF6 frame data")

    def test_sf6_character_alias_resolves_bare_move_name_like_canonical_name(self):
        for alias_query, canonical_query, character, move in (
            ("Gief lariat", "zangief lariat", "Zangief", "Double Lariat"),
            ("gief hellstab", "zangief hellstab", "Zangief", "Hellstab"),
            ("gief stomp", "zangief stomp", "Zangief", "Stomp"),
        ):
            with self.subTest(query=alias_query):
                alias_payload = bot.find_moves_in_text(alias_query)
                canonical_payload = bot.find_moves_in_text(canonical_query)
                self.assertEqual("frame", alias_payload.get("mode"))
                self.assertFalse(alias_payload.get("missing_scrolls_query"))
                rows = [(row.get("char_name"), row.get("moveName")) for row in alias_payload.get("rows", [])]
                self.assertEqual([(character, move)], rows)
                self.assertEqual(
                    rows,
                    [(row.get("char_name"), row.get("moveName")) for row in canonical_payload.get("rows", [])],
                )

    def test_sf6_alias_query_with_bot_mention_and_extra_words(self):
        payload = bot.find_moves_in_text("<@123456789> Gief lariat")
        self.assertEqual("frame", payload.get("mode"))
        self.assertEqual(["Double Lariat"], [row.get("moveName") for row in payload.get("rows", [])])

    def test_sf6_alias_does_not_strip_move_words_that_were_not_typed_as_the_alias(self):
        payload = bot.find_moves_in_text("gief double lariat")
        self.assertEqual(["Double Lariat"], [row.get("moveName") for row in payload.get("rows", [])])

    def test_manon_63214_and_manege_dore_aliases(self):
        for prompt_query in ("manon 63214P", "<@123456789> manon 63214P", "manon hcb p", "manon manege dore", "manon menage dore"):
            with self.subTest(query=prompt_query):
                payload = bot.find_moves_in_text(prompt_query)
                self.assertEqual("frame", payload.get("mode"))
                self.assertIn("Special Strength Options (Manon)", payload.get("data", ""))
                self.assertIn("624LP", payload.get("data", ""))
                self.assertIn("624PP", payload.get("data", ""))
        for query, expected_cmd in (
            ("manon 63214LP", "624LP"),
            ("manon 63214MP", "624MP"),
            ("manon 63214HP", "624HP"),
            ("manon 63214PP", "624PP"),
            ("manon od 63214p", "624PP"),
            ("manon lp manege dore", "624LP"),
            ("manon od menage dore", "624PP"),
        ):
            with self.subTest(query=query):
                payload = bot.find_moves_in_text(query)
                self.assertEqual("frame", payload.get("mode"))
                self.assertEqual([expected_cmd], [row.get("numCmd") for row in payload.get("rows", [])])

    def test_aki_fireball_aliases(self):
        from bubbot.runtime import message_router

        for query, expected_cmd in (
            ("aki fireball", "214LP"),
            ("<@123456789> aki fireball", "214LP"),
            ("a.k.i fireball", "214LP"),
            ("aki od fireball", "214PP"),
            ("aki ex fireball", "214PP"),
            ("aki fireball startup", "214LP"),
        ):
            with self.subTest(query=query):
                payload = bot.find_moves_in_text(query)
                self.assertEqual("frame", payload.get("mode"))
                self.assertEqual([expected_cmd], [row.get("numCmd") for row in payload.get("rows", [])])
                self.assertTrue(message_router._reads_as_frame_data(query))
        comp = bot.find_moves_in_text("aki regular vs od fireball startup")
        self.assertEqual(["214LP", "214PP"], [row.get("numCmd") for row in comp.get("rows", [])])

    def test_moves_containing_stop_words_resolve_and_claim_frame_data(self):
        from unittest.mock import patch
        from bubbot.runtime import message_router

        for query, expected_cmd in (
            ("aki claws of ya zi", "236236P"),
            ("marisa goddess of the hunt", "236236K"),
            ("elena song of the grasslands", "214214K"),
            ("ingrid order of the sun", "214214P"),
        ):
            with self.subTest(query=query):
                payload = bot.find_moves_in_text(query)
                self.assertEqual("frame", payload.get("mode"))
                self.assertEqual([expected_cmd], [row.get("numCmd") for row in payload.get("rows", [])])
                self.assertTrue(message_router._reads_as_frame_data(query))

        # Cover characters whose moves include stop words like "of" (e.g. Arjun's Arm of Justice).
        synthetic_arjun = [
            {"char_name": "Arjun", "moveName": "LP Arm of Justice", "cmnName": "", "numCmd": "236LP", "moveType": "special"},
            {"char_name": "Arjun", "moveName": "MP Arm of Justice", "cmnName": "", "numCmd": "236MP", "moveType": "special"},
            {"char_name": "Arjun", "moveName": "HP Arm of Justice", "cmnName": "", "numCmd": "236HP", "moveType": "special"},
            {"char_name": "Arjun", "moveName": "OD Arm of Justice", "cmnName": "", "numCmd": "236PP", "moveType": "special"},
        ]
        with patch.dict(bot.FRAME_DATA, {"arjun": synthetic_arjun}):
            prompt_payload = bot.find_moves_in_text("arjun arm of justice")
            self.assertEqual("frame", prompt_payload.get("mode"))
            self.assertTrue(prompt_payload.get("explicit_move_attempt"))
            self.assertIn("Special Strength Options (Arjun)", prompt_payload.get("data", ""))
            self.assertTrue(message_router._reads_as_frame_data("arjun arm of justice"))

            lp_payload = bot.find_moves_in_text("arjun lp arm of justice")
            self.assertEqual(["236LP"], [row.get("numCmd") for row in lp_payload.get("rows", [])])
            self.assertTrue(message_router._reads_as_frame_data("arjun lp arm of justice"))

            od_payload = bot.find_moves_in_text("arjun od arm of justice")
            self.assertEqual(["236PP"], [row.get("numCmd") for row in od_payload.get("rows", [])])

            # Non-move SF Stats queries for the same character must still stay non-frame-data.
            self.assertFalse(message_router._reads_as_frame_data("my arjun"))
            self.assertFalse(message_router._reads_as_frame_data("arjun vs ryu"))

    def test_description_is_a_frame_data_request(self):
        for query in (
            "johnny joker trick description",
            "@bub johnny joker trick description",
            "johnny joker trick desc",
            "johnny 236236s description",
        ):
            with self.subTest(query=query):
                payload = ggst_frame_data.find_moves_in_text(query)
                self.assertEqual("frame", payload.get("mode"))
                self.assertTrue(payload.get("frame_query"))
                self.assertEqual(["Joker Trick"], [row.get("moveName") for row in payload.get("rows", [])])
                self.assertIn("Startup", payload.get("data", ""))

    def test_millia_hair_car_alias_resolves_iron_savior_only_for_millia(self):
        for query in ("millia hair car", "<@123> millia hair car", "hair car millia", "millia hair car frame data"):
            with self.subTest(query=query):
                payload = ggst_frame_data.find_moves_in_text(query)
                self.assertEqual(
                    [("Millia", "Iron Savior", "214P")],
                    [(row.get("char_name"), row.get("moveName"), row.get("numCmd")) for row in payload.get("rows", [])],
                )
        self.assertEqual([], ggst_frame_data.find_moves_in_text("ky hair car").get("rows"))

    def test_character_move_aliases_ignore_spaces_and_punctuation(self):
        # Only "hair car" is registered; spacing variants must not need their own aliases.
        for query in ("millia haircar", "millia Hair-Car", "millia hair  car", "millia hairc ar", "haircar millia"):
            with self.subTest(query=query):
                rows = ggst_frame_data.find_moves_in_text(query).get("rows", [])
                self.assertEqual([("Millia", "Iron Savior")], [(row.get("char_name"), row.get("moveName")) for row in rows])
        self.assertNotIn("haircar", ggst_frame_data.GGST_CHARACTER_MOVE_ALIASES["millia"])
        lookup = ggst_frame_data.lookup_character_move_alias
        self.assertEqual("623S", lookup("sol", "s vv"))
        self.assertEqual("623S", lookup("sol", "SVV"))
        self.assertIsNone(lookup("sol", "haircar"))
        self.assertIsNone(lookup("unknown", "svv"))
        self.assertIsNone(lookup("sol", ""))

    def test_description_synonym_is_exact_only(self):
        self.assertIn("framedata", normalize_query_terms("ky stun dipper description"))
        for word in ("deception", "descriptoin", "describe"):
            with self.subTest(word=word):
                self.assertEqual(word, normalize_query_terms(word))


if __name__ == "__main__":
    unittest.main()
