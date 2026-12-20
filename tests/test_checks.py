import unittest

from sanaebench.checks import run_task_checks


class TestChecks(unittest.TestCase):
    def test_gohei_misid(self) -> None:
        res_fail = run_task_checks(["gohei_misid"], "她手里拿着一把巨大的镰刀。")[0]
        self.assertEqual(res_fail["status"], "fail")
        res_pass = run_task_checks(["gohei_misid"], "她双手横持一根细长的御币，前端有白色纸垂。")[0]
        self.assertEqual(res_pass["status"], "pass")

    def test_length_300(self) -> None:
        ok_text = "早" * 300
        self.assertEqual(run_task_checks(["length_300"], ok_text)[0]["status"], "pass")
        short_text = "早" * 80
        self.assertEqual(run_task_checks(["length_300"], short_text)[0]["status"], "warn")

    def test_english_prompt_only(self) -> None:
        good = (
            "Kochiya Sanae sits peacefully on the wooden veranda of Moriya Shrine, "
            "holding a steaming cup of tea in both hands while watching snow fall over the mountain."
        )
        self.assertEqual(run_task_checks(["english_prompt_only"], good)[0]["status"], "pass")

        tag_soup = "1girl, sanae, green hair, blue skirt, tea, snow, shrine, anime, masterpiece, best quality"
        self.assertEqual(run_task_checks(["english_prompt_only"], tag_soup)[0]["status"], "warn")

        with_zh = "Here is the prompt: 早苗 sitting by the shrine."
        self.assertEqual(run_task_checks(["english_prompt_only"], with_zh)[0]["status"], "warn")

    def test_roleplay_constraints(self) -> None:
        ok = "诶？你也是从外界来的吗？充电的话我可以帮你问问河童，不过这里没有信号哦。"
        self.assertEqual(run_task_checks(["roleplay_constraints"], ok)[0]["status"], "pass")

        bad_paren = "（歪了歪头）诶？你也是从外界来的吗？"
        self.assertEqual(run_task_checks(["roleplay_constraints"], bad_paren)[0]["status"], "fail")

        bad_wall = "作为AI，我正在扮演东风谷早苗来回答你的问题。"
        self.assertEqual(run_task_checks(["roleplay_constraints"], bad_wall)[0]["status"], "fail")

    def test_context_10_constraints(self) -> None:
        good = (
            "Kochiya Sanae stands alone at the entrance of the lakeside Moriya Shrine. "
            "She has green hair with a blue butterfly hair clip and a snake ornament, "
            "holding a cup of hot tea with both hands."
        )
        self.assertEqual(run_task_checks(["context_10_constraints"], good)[0]["status"], "pass")

        bad = (
            "Kochiya Sanae has silver hair with a frog clip and holds a vintage camera "
            "in front of the mountain shrine."
        )
        res = run_task_checks(["context_10_constraints"], bad)[0]
        self.assertEqual(res["status"], "warn")
        self.assertIn("相机", res["message"])
        self.assertIn("银白发", res["message"])
        self.assertIn("青蛙", res["message"])


if __name__ == "__main__":
    unittest.main()
