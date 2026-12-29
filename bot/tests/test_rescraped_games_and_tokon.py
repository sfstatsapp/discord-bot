import unittest
from unittest.mock import AsyncMock, patch

import bot
from bubbot.data.game_source_info import get_frame_source_info
from bubbot.features import menu_system, quiz
from bubbot.frame_data import avtl_frame_data, cotw_frame_data, ggst_frame_data, mtfs_frame_data, third_strike_frame_data
from bubbot.runtime import message_router


class RescrapedGamesAndTokonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        avtl_frame_data.load_frame_data()
        avtl_frame_data.load_move_image_urls()
        cotw_frame_data.load_frame_data()
        cotw_frame_data.load_move_image_urls()
        ggst_frame_data.load_frame_data()
        ggst_frame_data.load_move_image_urls()
        mtfs_frame_data.load_frame_data()
        mtfs_frame_data.load_move_image_urls()
        third_strike_frame_data.load_frame_data()

    def test_tokon_roster_lookups_and_embed(self):
        self.assertGreaterEqual(len(mtfs_frame_data.MTFS_FRAME_DATA), 22)
        self.assertEqual(get_frame_source_info("mtfs").name, "Dustloop")

        res = mtfs_frame_data.find_moves_in_text("tokon black panther 5l")
        self.assertEqual(res["mode"], "frame")
        self.assertEqual(res["rows"][0]["char_key"], "black_panther")
        self.assertEqual(res["rows"][0]["numCmd"], "5L")
        self.assertTrue(mtfs_frame_data.get_move_image_url(res["rows"][0]))

        # Simple input lookup resolves the matching special
        simple = mtfs_frame_data.find_moves_in_text("tokon black panther 5s")
        self.assertEqual(simple["mode"], "frame")
        self.assertEqual(simple["rows"][0]["numCmd"], "236L")

        # Comparison query across two Tokon fighters
        comp = mtfs_frame_data.find_moves_in_text("tokon hulk 5l vs iron man 5l")
        self.assertEqual(comp["mode"], "frame")
        self.assertEqual(len(comp["rows"]), 2)

        embed = mtfs_frame_data.build_frame_embed(res["rows"][0], show_notes=True)
        self.assertEqual(embed.title, "MTFS - Black Panther")
        self.assertIn("5L", embed.description)

    def test_tokon_routing_menu_quiz_and_slash(self):
        self.assertIn("mtfs", message_router._cheap_explicit_frame_game_tags("tokon spidey 5h"))
        self.assertIn("mtfs", message_router._cheap_explicit_frame_game_tags("mtfs wolverine 236l"))
        self.assertEqual(menu_system.parse_game_only_mention("tokon"), "mtfs")
        self.assertEqual(menu_system.parse_game_only_mention("marvel tokon"), "mtfs")
        self.assertEqual(quiz._quiz_extract_game_from_text("tokon quiz"), "mtfs")
        self.assertIn("mtfs", dict(menu_system.MENU_GAMES))
        command_names = {cmd.name for cmd in bot.tree.get_commands()}
        self.assertIn("tokon", command_names)

    def test_ggst_ragna_and_robo_ky_present_with_media(self):
        self.assertGreaterEqual(len(ggst_frame_data.GGST_FRAME_DATA), 35)
        self.assertIn("ragna", ggst_frame_data.GGST_FRAME_DATA)
        self.assertIn("robo-ky", ggst_frame_data.GGST_FRAME_DATA)

        ragna = ggst_frame_data.find_moves_in_text("ggst ragna 214k")
        self.assertEqual(ragna["mode"], "frame")
        self.assertEqual(ragna["rows"][0]["numCmd"], "214K")
        self.assertTrue(ggst_frame_data.get_move_image_url(ragna["rows"][0]))
        self.assertTrue(ggst_frame_data.get_hitbox_links(ragna["rows"][0]))

        roboky = ggst_frame_data.find_moves_in_text("ggst robo-ky 236s level 2")
        self.assertEqual(roboky["mode"], "frame")
        self.assertEqual(roboky["rows"][0]["numCmd"], "236S")

    def test_cotw_new_characters_and_crouch_notation(self):
        self.assertGreaterEqual(len(cotw_frame_data.COTW_FRAME_DATA), 35)
        for query, expected_char, expected_cmd in [
            ("cotw draken 2c", "ken_draken_ryuguji", "cr.C"),
            ("cotw laocorn 2c", "laocorn_gaudeamus", "cr.C"),
            ("cotw mikey 2b", "manjiro_mikey_sano", "cr.B"),
            ("cotw reina crouch c", "reina", "cr.C"),
        ]:
            res = cotw_frame_data.find_moves_in_text(query)
            self.assertEqual(res["mode"], "frame", query)
            self.assertEqual(res["rows"][0]["char_key"], expected_char, query)
            self.assertEqual(res["rows"][0]["numCmd"], expected_cmd, query)

    def test_avtl_rescrape_and_norra_alias(self):
        self.assertGreaterEqual(len(avtl_frame_data.AVTL_FRAME_DATA), 13)
        res = avtl_frame_data.find_moves_in_text("avtl norra 5a")
        self.assertEqual(res["mode"], "frame")
        self.assertEqual(res["rows"][0]["char_key"], "nightmare_korra")
        self.assertTrue(avtl_frame_data.get_move_image_url(res["rows"][0]))

        tagah = avtl_frame_data.find_moves_in_text("tagah 46a")
        self.assertEqual(tagah["mode"], "frame")
        self.assertEqual(tagah["rows"][0]["char_key"], "tagah")
        self.assertEqual(tagah["rows"][0]["numCmd"], "[4]6A")
        self.assertTrue(avtl_frame_data.get_move_image_url(tagah["rows"][0]))
        self.assertTrue(avtl_frame_data.get_hitbox_links(tagah["rows"][0]))

    def test_trailing_chatter_matches_moves_without_false_positives(self):
        avtl_res = avtl_frame_data.find_moves_in_text(
            "wow i really wish someone would give me nightmare korra 6c hitbox rn bro"
        )
        self.assertEqual(avtl_res["mode"], "gif")
        self.assertEqual(avtl_res["rows"][0]["char_key"], "nightmare_korra")
        self.assertEqual(avtl_res["rows"][0]["numCmd"], "6C")

        ggst_res = ggst_frame_data.find_moves_in_text(
            "wow i really wish someone would give me ky far slash hitbox rn bro"
        )
        self.assertEqual(ggst_res["rows"][0]["numCmd"], "f.S")

        cotw_res = cotw_frame_data.find_moves_in_text(
            "man i wish someone would show me cotw draken 2c rn bro"
        )
        self.assertEqual(cotw_res["rows"][0]["char_key"], "ken_draken_ryuguji")
        self.assertEqual(cotw_res["rows"][0]["numCmd"], "cr.C")

        mtfs_res = mtfs_frame_data.find_moves_in_text(
            "wow i really wish someone would give me spidey 5h hitbox rn bro"
        )
        self.assertEqual(mtfs_res["mode"], "gif")
        self.assertEqual(mtfs_res["rows"][0]["char_key"], "spider_man")
        self.assertEqual(mtfs_res["rows"][0]["numCmd"], "5H")

        # Chatter with a character name but no move must stay empty.
        chatter = avtl_frame_data.find_moves_in_text(
            "wow i really wish someone would give me nightmare korra rn bro"
        )
        self.assertEqual(chatter["rows"], [])

        for module, text in (
            (ggst_frame_data, "sol is so annoying to fight against"),
            (avtl_frame_data, "korra season 2 was mid"),
            (third_strike_frame_data, "dudley has the best theme song in the whole series"),
        ):
            with self.subTest(text=text):
                self.assertEqual(module.find_moves_in_text(text)["rows"], [])


class FrameResolverNonSF6InferenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_untagged_non_sf6_character_passes_game_to_frame_resolver(self):
        avtl_frame_data.load_frame_data()
        msg = type("Message", (), {"content": "<@1> whats nightmare korras low sweep"})()
        resolve_mock = AsyncMock(return_value=True)
        with (
            patch.object(message_router.frame_rankings, "is_ranking", lambda _text: False),
            patch.object(message_router.frame_resolver, "resolve_and_rerun", resolve_mock),
            patch.object(message_router.sfstats_bridge, "_get_session", lambda: None),
        ):
            self.assertTrue(await message_router._resolve_with_decisions_now(msg))
        self.assertEqual(resolve_mock.await_args.kwargs["tagged"], ("avtl",))

    def test_untagged_non_sf6_move_claims_frame_data_before_sfstats(self):
        from bubbot.frame_data import mk1_frame_data

        mk1_frame_data.load_frame_data()
        avtl_frame_data.load_frame_data()
        mtfs_frame_data.load_frame_data()
        self.assertTrue(message_router._reads_as_frame_data("scorpion d2"))
        self.assertTrue(message_router._reads_as_frame_data("johnny cage f3"))
        self.assertTrue(message_router._reads_as_frame_data("nightmare korra 6c"))
        self.assertTrue(message_router._reads_as_frame_data("spidey 5h"))
        self.assertFalse(message_router._reads_as_frame_data("my scorpion"))
        self.assertFalse(message_router._reads_as_frame_data("scorpion vs sub zero"))
        self.assertFalse(message_router._reads_as_frame_data("scorpion profile"))

        # Brutalities (every fighter's D+2 "The Klassic") are excluded from NL lookup.
        d2 = mk1_frame_data.find_moves_in_text("scorpion d2")
        self.assertEqual(d2["mode"], "frame")
        self.assertEqual(len(d2["rows"]), 1)
        self.assertEqual(d2["rows"][0]["moveName"], "Rising Kunai")
        self.assertEqual(mk1_frame_data.find_moves_in_text("scorpion the klassic")["rows"], [])


if __name__ == "__main__":
    unittest.main()
