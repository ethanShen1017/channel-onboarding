from dataclasses import replace
import unittest

from onboarding import Binding, Envelope, Rehearsal


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.hub = Rehearsal()
        self.binding = Binding("wechat", "primary", "desktop", "first", "alpha")
        self.hub.provision(self.binding)
        self.item = Envelope("alpha", "wechat", "primary", 1, "message", "sample")

    def ready(self):
        self.hub.verify("alpha", "wechat", "primary")
        self.hub.sync("alpha", [], history=True)
        self.hub.activate("alpha")

    def test_one_route_and_dedicated_resources(self):
        for changes in (dict(route="official", receiver="new", workspace="new"),
                        dict(account="secondary", workspace="new"),
                        dict(account="secondary", receiver="new")):
            with self.assertRaises(ValueError):
                self.hub.provision(replace(self.binding, **changes))

    def test_mismatch_pauses_existing_account(self):
        self.ready()
        with self.assertRaises(ValueError):
            self.hub.verify("alpha", "wechat", "secondary")
        with self.assertRaises(ValueError):
            self.hub.sync("alpha", [self.item])

    def test_history_and_replays_never_trigger_review(self):
        self.hub.verify("alpha", "wechat", "primary")
        with self.assertRaises(ValueError):
            self.hub.activate("alpha")
        self.assertEqual(self.hub.sync("alpha", [self.item], history=True), ["archive"])
        self.hub.activate("alpha")
        self.assertEqual(self.hub.sync("alpha", [self.item]), ["duplicate"])

    def test_gap_rolls_back_whole_page(self):
        self.ready()
        with self.assertRaises(ValueError):
            self.hub.sync("alpha", [self.item, replace(self.item, sequence=3, event="third")])
        self.assertEqual(self.hub.receivers["alpha"].cursor, 0)
        self.assertEqual(self.hub.sync("alpha", [self.item]), ["review"])
        with self.assertRaises(ValueError):
            self.hub.sync("alpha", [replace(self.item, media=True)])

    def test_group_and_outbound_filters(self):
        self.ready()
        group = replace(self.item, kind="group")
        items = [group, replace(group, sequence=2, event="second", mentioned=True, media=True),
                 replace(group, sequence=3, event="third", outgoing=True)]
        self.assertEqual(self.hub.sync("alpha", items), ["quiet", "stage-media", "archive"])

    def test_two_accounts_can_reuse_event_labels(self):
        self.ready()
        self.hub.provision(Binding("wechat", "secondary", "official", "second", "bravo"))
        self.hub.verify("bravo", "wechat", "secondary")
        self.hub.sync("bravo", [], history=True)
        self.hub.activate("bravo")
        other = replace(self.item, receiver="bravo", account="secondary")
        with self.assertRaises(ValueError):
            self.hub.sync("alpha", [other])
        self.assertEqual(self.hub.sync("bravo", [other]), ["review"])
        self.assertEqual(self.hub.sync("alpha", [self.item]), ["review"])


if __name__ == "__main__":
    unittest.main()
