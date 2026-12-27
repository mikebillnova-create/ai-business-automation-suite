# n8n automations that check themselves

[![tests](https://github.com/mikebillnova-create/ai-business-automation-suite/actions/workflows/test.yml/badge.svg)](https://github.com/mikebillnova-create/ai-business-automation-suite/actions/workflows/test.yml)

Six n8n workflows for work that costs a small company hours every week: invoices, new leads, the weekly report, finding the right answer in your own documents and writing up a safety walk. They all follow one idea: **AI may prepare the work, plain code checks it, and a person decides about money.**

![Workflow E after a run](docs/workflow_e.png)

| Workflow | What it does for you | Result on the sample data |
|---|---|---|
| **A. Invoices** | Reads invoices, stops wrong totals and duplicates, and waits for a person when the amount is large | 10 received: 5 booked, 1 booked after approval, 1 rejected, 3 stopped |
| **B. Leads** | Gives every lead a score with the reasons next to it and picks the follow-up | 10 received: 3 priority, 2 qualified, 3 for the monthly update, 2 stopped |
| **C. Weekly report** | Puts three sources on one page and names the days that are far from normal | 21 rows, 2 odd days found |
| **D. Fresh knowledge** | Finds notes that are too old, notes with a newer source and notes with a secret inside, and writes the question for the owner | 9 notes: 4 fresh, 4 questions, 1 kept out |
| **E. Answers with proof** | AI answers a question from your notes and must quote one sentence. Code looks that sentence up. Not found? Then the question goes to a person | 4 questions with the test model: 2 answered, 1 invented answer stopped, 1 honest "the notes do not say" |
| **F. Safety walk to draft report** (in Dutch) | AI turns the notes of a safety walk into points with a risk, a measure and an urgency. Code looks up the sentence each point quotes, stops points that name a law or standard it recognises, and lists every sentence that is not in the report. Whether the risk and the measure are right is for the safety adviser, who checks and signs | 8 sentences with the test model: 2 points kept, 3 stopped, 6 sentences listed for a second look |

A to D run without any key or account. E and F need one model account.

## Try it

Download a file from [`workflows/`](workflows), open n8n, choose *Import from file* and press *Execute workflow*. The yellow note in each workflow tells you what you are looking at.

## Tested in a real n8n

```bash
docker run --rm -v "$PWD":/repo:ro --entrypoint node docker.n8n.io/n8nio/n8n:3.7.4 /repo/test/run.js
```

This starts n8n, runs all six workflows and compares the results. The test also tries to break them:

- it opens the approval link without answering, as a chat app does for a preview, and nothing may be approved;
- it sends the same lead twice through the web form, and the second one has to stop;
- it sends the same lead 20 times at the same moment, and only one may get through;
- it uses a model that makes up a fact with a fake quote, and nobody may see that answer;
- it uses a model that invents an observation and quotes a law article in a safety report, and both have to stay out of the draft.

GitHub repeats the test after every change.

## Before you use it for real

All data in here is made up. For your own company you still need to:

1. replace the sample steps with your mailbox, form or sheets;
2. add your account to the Slack steps, which are switched off now, or use Teams, Telegram or email instead;
3. set header authentication on the two web addresses (B and E);
4. start n8n with `N8N_CONCURRENCY_PRODUCTION_LIMIT=1`. n8n saves what it remembers when a run ends, so runs that overlap do not see each other. Without this setting all 20 equal leads got through; with it, one did. It makes every workflow on that n8n wait its turn;
5. keep the numbers you have already handled in your own database, with a unique key, when the volume grows.

## Who made this

Mike Dufour, automation and AI engineer from the Netherlands. I build systems like these, tests included: [havendigital.co.uk](https://havendigital.co.uk). MIT license.
