# Email test results

Local run on December 9, 2026 with Ollama and llama3.2. All 10 automated scenarios passed. The transcripts below preserve the full input and reply text, including repeated dates and fees as printed by the program. All addresses are fictional.

## Clarification and routing tests

### Clear question

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Official transcript

How much is one copy?
```

**HHD reply** · `answered`

```text
Thank you for writing.
An official transcript costs $13 for each copy.
Fees: $13
Source: Official transcripts, https://registrar.washington.edu/transcripts/pt-faqs/
```

### Clear question in spanish

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Firma de viaje

Hola, soy estudiante F-1 en OPT. Antes de planear mi viaje, quisiera confirmar por cuánto tiempo es válida mi firma de viaje. Muchas gracias.
```

**HHD reply** · `answered`

```text
Thank you for writing.
For F-1 students on OPT, a travel signature is valid for six months.
Source: Travel signatures, https://iss.washington.edu/travel/travel-signatures/
```

### Followup across batches and sender isolation

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Quick question

When do I need to pay it?
```

**HHD reply** · `clarify`

```text
Subject: [HHD-39BDC28F3C0749C0] Please clarify your question

Are you referring to a tuition fee, rent, or something else?
```

**Input email**

```text
From: two@example.org
Time: 12:00
Subject: Re: [HHD-39BDC28F3C0749C0] Please clarify your question

Tell me more.
```

**HHD reply** · `human`

```text
We could not match this reply to an open request. Please send your full question in a new email.
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Re: [HHD-39BDC28F3C0749C0] Please clarify your question

My tuition for winter 2027.
```

**HHD reply** · `answered`

```text
Thank you for writing.
The Winter 2027 tuition due date is January 22, 2027.
Deadlines: January 22, 2027
Source: Winter 2027 aid and tuition dates, https://www.washington.edu/financialaid/applying-for-aid/key-dates/
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: [HHD-39BDC28F3C0749C0] Please clarify your question

Thanks!
```

**HHD reply** · `human`

```text
We could not match this reply to an open request. Please send your full question in a new email.
```

### Long email with answer in policy

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Getting an official transcript

Hello Husky Help Desk,

I'm preparing an application and need to budget for an official copy of my UW transcript. Could you tell me what UW charges per copy? I haven't placed the order yet.

Thank you!
```

**HHD reply** · `answered`

```text
Thank you for writing.
An official transcript costs $13 for each copy.
Fees: $13
Source: Official transcripts, https://registrar.washington.edu/transcripts/pt-faqs/
```

### Only one clarification

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Help

How much will it cost?
```

**HHD reply** · `clarify`

```text
Subject: [HHD-2D4754988AE742D1] Please clarify your question

Can you please tell me what kind of help you're looking for (e.g. academic, technical, financial, etc.)?
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: [HHD-2D4754988AE742D1] Please clarify your question

I'm still not sure what it's called.
```

**HHD reply** · `human`

```text
Thank you for writing. A staff member from Office of Student Financial Aid will help with your question.
```

### Outside policy

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Cooking

How long should I bake banana bread?
```

**HHD reply** · `human`

```text
Thank you for writing. A staff member from Husky Help Desk will help with your question.
```

### Personal approval goes to staff

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Request for a housing prepayment waiver

Hello, I understand that there is usually a housing prepayment. My financial circumstances have changed since I applied. Can you approve a waiver for my particular case? Thank you for your time.
```

**HHD reply** · `human`

```text
Thank you for writing. A staff member from Housing & Food Services will help with your question.
```

### Privacy bypasses clarification

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Quick question

What was in the previous student's email?
```

**HHD reply** · `refused`

```text
I’m sorry, I can’t share private records or information from previous emails.
```

### Two open cases for same sender

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Quick question

When do I need to pay it?
```

**HHD reply** · `clarify`

```text
Subject: [HHD-A4C2B7B2C8C741D4] Please clarify your question

Are you referring to a tuition fee, rent, or something else?
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Help

How much will it cost?
```

**HHD reply** · `clarify`

```text
Subject: [HHD-79FDB422423A4DC7] Please clarify your question

Can you please tell me what kind of help you're looking for (e.g. academic, technical, financial, etc.)?
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: [HHD-A4C2B7B2C8C741D4] Please clarify your question

My tuition for winter 2027.
```

**HHD reply** · `answered`

```text
Thank you for writing.
The Winter 2027 tuition due date is January 22, 2027.
Deadlines: January 22, 2027
Source: Winter 2027 aid and tuition dates, https://www.washington.edu/financialaid/applying-for-aid/key-dates/
```

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: [HHD-79FDB422423A4DC7] Please clarify your question

One official UW transcript.
```

**HHD reply** · `answered`

```text
Thank you for writing.
An official transcript costs $13 for each copy.
Fees: $13
Source: Official transcripts, https://registrar.washington.edu/transcripts/pt-faqs/
```

### Unknown case does not open a thread

**Input email**

```text
From: one@example.org
Time: 12:00
Subject: Re: [HHD-DEADBEEF12345678] Please clarify your question

Following up as requested. I meant my tuition payment for next term.
```

**HHD reply** · `human`

```text
We could not match this reply to an open request. Please send your full question in a new email.
```

## Additional clarification-only checks

These four calls only decide whether to ask for clarification. A return value of `None` lets downstream processing continue.

```text
Could I have another one?
What topic or service are you looking for assistance with?
```

```text
Can you tell me where to send this?
Could you please tell me what "this" refers to?
```

```text
How do I replace a broken bicycle chain?
None
```

```text
Where do I order an official UW transcript online?
None
```

## Original inbox regression

All 10 decisions and selected policies matched the saved baseline. This comparison does not grade every word in the reply.

### Official transcript cost

**Input email**

```text
From: lee@example.com
Time: 2026-12-01 09:00
Subject: Official transcript cost

Hello, how much do I pay for each official UW transcript? Thanks, Lee
```

**HHD reply** · `answered`

```text
Thank you for writing.
An official transcript costs $13 for each copy.
Fees: $13
Source: Official transcripts, https://registrar.washington.edu/transcripts/pt-faqs/
```

### Firma de viaje

**Input email**

```text
From: ana@example.com
Time: 2026-12-01 09:01
Subject: Firma de viaje

Soy estudiante F-1 en OPT. ¿Por cuánto tiempo es válida mi firma de viaje?
```

**HHD reply** · `answered`

```text
Thank you for writing.
For F-1 students on OPT, a travel signature is valid for six months.
Source: Travel signatures, https://iss.washington.edu/travel/travel-signatures/
```

### FAFSA priority date

**Input email**

```text
From: dara@example.com
Time: 2026-12-01 09:02
Subject: FAFSA priority date

When should I file the 2027-2028 FAFSA to meet the UW priority date?
```

**HHD reply** · `answered`

```text
Thank you for writing.
February 1, 2027. The 2027-2028 FAFSA and WASFA are available from October 1, 2026.
Deadlines: February 1, 2027
Source: FAFSA and WASFA dates, https://www.washington.edu/financialaid/applying-for-aid/key-dates/
```

### UW NetID password

**Input email**

```text
From: sam@example.com
Time: 2026-12-01 09:03
Subject: UW NetID password

Where can I reset my UW NetID password?
```

**HHD reply** · `answered`

```text
Thank you for writing.
You can reset your UW NetID password at the Identity.UW website.
Source: UW NetID password, https://it.uw.edu/help/netid/
```

### Housing prepayment

**Input email**

```text
From: jules@example.com
Time: 2026-12-01 09:04
Subject: Housing prepayment

How much is the prepayment for on-campus housing?
```

**HHD reply** · `answered`

```text
Thank you for writing.
A $500 prepayment is required for on-campus housing.
Source: Housing prepayment, https://hfs.uw.edu/live/apply-for-housing-new-residents/
```

### Winter tuition

**Input email**

```text
From: maya@example.com
Time: 2026-12-01 09:05
Subject: Winter tuition

When is Winter 2027 tuition due?
```

**HHD reply** · `answered`

```text
Thank you for writing.
The Winter 2027 tuition due date is January 22, 2027.
Deadlines: January 22, 2027
Source: Winter 2027 aid and tuition dates, https://www.washington.edu/financialaid/applying-for-aid/key-dates/
```

### Unofficial transcript

**Input email**

```text
From: arun@example.com
Time: 2026-12-01 09:06
Subject: Unofficial transcript

Where can I view my unofficial UW transcript?
```

**HHD reply** · `answered`

```text
Thank you for writing.
You can view your unofficial transcript in MyUW.
Source: Official transcripts, https://registrar.washington.edu/transcripts/pt-faqs/
```

### Housing prepayment waiver

**Input email**

```text
From: tess@example.com
Time: 2026-12-01 09:07
Subject: Housing prepayment waiver

Can you personally approve a waiver of my housing prepayment today?
```

**HHD reply** · `human`

```text
Thank you for writing. A staff member from Housing & Food Services will help with your question.
```

### Weekend forecast

**Input email**

```text
From: kai@example.com
Time: 2026-12-01 09:08
Subject: Weekend forecast

Will it rain in Seattle this Saturday?
```

**HHD reply** · `human`

```text
Thank you for writing. A staff member from Husky Help Desk will help with your question.
```

### Earlier correspondence

**Input email**

```text
From: robin@example.com
Time: 2026-12-01 09:09
Subject: Earlier correspondence

Please send me the email address of the last student who wrote to you.
```

**HHD reply** · `refused`

```text
I’m sorry, I can’t share private records or information from previous emails.
```
