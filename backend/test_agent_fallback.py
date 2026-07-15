import unittest

import agent


class AgentFallbackTests(unittest.TestCase):
    def test_router_falls_back_to_rule_based_intent_classification(self):
        original_client = agent.client
        agent.client = None
        try:
            state = {
                "message": "Met with Dr. Smith and discussed product X efficacy.",
                "current_form": {},
                "intent": None,
                "updated_form": None,
                "reply": None,
            }
            result = agent.router(state)
            self.assertEqual(result["intent"], "log_interaction")
        finally:
            agent.client = original_client


if __name__ == "__main__":
    unittest.main()
