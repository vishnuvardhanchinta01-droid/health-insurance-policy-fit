# Critic check (tune split, R1 answers judged correct by Haiku)

- False rejections: 4 of 25 correct original answers rejected (care-02-q1, reassure-04-q1, tata-02-q2, care-12-q1); call errors: 0.
- Detection, injected negation: 5 of 5 rejected (the Verifier passes all of them).
- Detection, injected unsupported: 5 of 5 rejected (the Verifier passes all of them).

Caveats: n is small, the judge and the critic are both Haiku-family, the 25 answers are originals (not rewrites), and the injected errors are blunt. Read the numbers as a smoke test, not a rate.

- rejected care-02-q1: changed_meaning: The cited clause says the policy is void and premium forfeited, and then, in continuation, the Company 'may also adjust' cover and/or premium. It is an additional option alongside voiding, not an alternative to it. 'Instead' presents adjustment as a replacement for voiding, which the passage does not say.
- rejected reassure-04-q1: dropped_condition: The evidence has two trigger cases for the road ambulance benefit: (a) immediate transport from the place of injury or illness to a Hospital, and (b) transfer from the existing Hospital to another Hospital with advanced facilities. The answer presents only case (b) as when the benefit applies, so the emergency transport from the scene is left out. The first answer sentence also says the Rs. 2,000 covers road ambulance expenses generally, which that omission makes misleading.
- rejected tata-02-q2: wrong_reference: The cited passage 4.9~1 covers only portability to other insurers. Its wording says nothing about migration staying with the same insurer. That point is supported only by 1.i.26 and 4.8, which are not cited on this sentence.
- rejected care-12-q1: dropped_condition: Clause 5.1.5(d) limits the 'only indemnified under the chosen policy' rule to where the insured has policies from more than one insurer covering the same risk on an indemnity basis. The answer states the rule without that scope, so it reads as applying to any multiple-policy situation. The passage does not support that broader reading.

## Reading of the 4 rejections (from the critic's own reasons; I did NOT check the pages)
The rejected answers are the originals the Haiku judge called correct, so "false rejection" assumes the judge was right. Three of the four name a concrete omission or misplaced citation
(tata-02-q2 a claim cited to the wrong passage, reassure-04-q1 one of two ambulance triggers left out, care-12-q1 a scope limit left out); care-02-q1 ("Instead") looks like a nitpick.
Owner: open those four pages before calling it a 16% false-rejection rate; it may be closer to 1 of 25 (or the judge may be lenient). The critic was not tuned on these results.
The cost of a rejection in the app is only a fallback to the verified original answer.

## Owner's reading (25 Nov, `critic_owner_marks.csv`)
- reassure-04-q1: real flaw (one of two ambulance triggers left out); the judge had called it correct.
- care-02-q1, tata-02-q2, care-12-q1: nitpicks.
- So the critic wrongly rejected 3 of 25 correct answers (12%) and caught 1 real omission. Above the bar of 2 or fewer, so it ships off by default.
