# Channel onboarding rehearsal

Rehearse account isolation, route selection and message synchronization before connecting a channel. This small Python model uses synthetic WeChat, WhatsApp and Telegram envelopes. It contains no sign-in flow, account data, platform libraries or live transport. [中文快速上手](README.zh-CN.md)

## Run the example

From this directory, use Python 3.10+ with no external packages.

```sh
python onboarding.py rehearsal.json
python -m unittest -v
```

The sample provisions two WeChat accounts and one account each for WhatsApp and Telegram. All reuse the event label `latest`. The final pages illustrate four separate decisions.

| Receiver | Account route | Live decision | Cursor |
| --- | --- | --- | --- |
| alpha | WeChat primary, desktop | review, then duplicate | 2 |
| bravo | WeChat secondary, official | stage-media | 1 |
| charlie | WhatsApp primary, official | quiet, unmentioned group | 1 |
| delta | Telegram primary, official | archive, outgoing echo | 1 |

The program prints decisions only. It never sends replies, downloads media or marks messages as read. A failed plan exits with code 2. Each execution starts with empty memory.

## Rehearsal checklist

1. **Assign resources.** In `bindings`, choose one route per channel/account pair. Supply distinct receiver and workspace labels for every binding. Keep real session storage, directories and account data out of the fixture. A second account needs its own resources even if the same person manages both.
2. **Choose an observation.** The `official` label models a provider event receiver. The `desktop` label models a dedicated local client profile. For either route the host must independently establish which account is actually active. These labels are simulation inputs and make no claim about which features a platform offers. The model uses the same event format for both.
3. **Verify before activation.** The first page for each receiver uses `mode: history` with the independently observed channel and account. A mismatch pauses the receiver. An empty history is valid. Imported events advance the cursor without triggering any live action.
4. **Replay a live page.** Supply `mode: live` only after history. Each envelope carries channel, account, chat, event and a positive sequence number. The receiver is inherited from the page. Use lowercase symbolic labels up to 48 characters. Set optional `kind` to `group` for groups. Optional flags are `mentioned`, `outgoing` and `media`.
5. **Exercise recovery.** Repeat an identical event to see `duplicate`. Change a replay's content or skip a sequence number to test a rejection. A failed page leaves the prior event index and cursor unchanged. Restore the missing entries in order and retry. During a simulated account switch, pause the old route before verifying a new observation. Never reuse another account's workspace.

For API-level tests, create a `Rehearsal`, then call `provision`, `verify`, `sync(..., history=True)`, `activate` and `sync`. `pause` blocks ingestion until verification and activation. The CLI performs verification and activation automatically around history pages.

## Interpretation and limits

The simulator archives historical and outbound events, keeps unmentioned groups quiet and flags other inbound messages for review or media staging. Actual permissions, mention detection, adapter health, authentication and transport-specific event normalization belong to a host application. A review decision grants no permission to send.

The sequence is an invented, contiguous per-account counter starting at 1. It is not a platform message number. The event index and cursor exist only in memory, and a full page is buffered. There is no durable queue, concurrent worker coordination, actual filesystem isolation, read-state synchronization or service provisioning. Use the fixture as a policy rehearsal and adapt the assumptions before evaluating a real integration.

## Related work

[Project directory and development notes](https://github.com/ethanShen1017/engineering-projects) · [MIT license](LICENSE)
