# Deciding how something is built

For a choice that is costly to reverse: data, interfaces, dependencies, background work, splitting things. A small choice needs one line with its reason, not this page.

## Write this down first, ten lines are enough

1. The problem, the outcome that counts, what must never happen, what you leave alone.
2. What is measured, what is assumed. Which unknown would change the choice?
3. How it works today and how a similar thing was solved here (its decisions, its commit messages). Leaving it as it is, is an option.
4. Two or three options against the same few points. Name the one point that decides. No invented scores or numbers.
5. Can a cheap test settle the unknown? Do that first.
6. The choice, what you rejected and why, how it fails, how to get back, what would make you decide again.

After it runs: compare with what you expected and correct the decision.

## The questions that come back

| You think of | First ask | Do it when | Do not when |
| --- | --- | --- | --- |
| A new component or helper | Does one almost fit? | It has another purpose, or the old one would need switches for everything | It looks the same today by chance |
| One shared piece for two uses | Do they change for the same reason? | A fix in one is always a fix in the other | They only look alike. Two copies are cheaper than one wrong abstraction |
| A dependency | Can 50 clear lines do it? | It is hard to get right: dates, encryption, parsing | It saves typing. Look at size, age, licence, what it pulls in |
| Background work | Does the next step need the result? (D-01) | A later answer is fine, and doing it twice is harmless | The caller acts on the outcome: payment, booking, permission |
| A cache | What is wrong while it is old, and who notices? | Reading is slow, measured, and old data is harmless for a stated time | Permissions, balances, or nobody can say when it must be cleared |
| Splitting a service | Who must change or scale on its own? | Different owners or different load, and no shared transaction | It feels large. A split turns one transaction into two that can half fail |
| Trying again automatically | What if the first try worked? (W-01, W-02) | The same id is sent again, or it only reads | A repeat has a second effect |

## If data or other programs depend on it

- Old and new run side by side for a while. Test old reader with new data and new reader with old data.
- Stop it half way and run it again. State how you would notice a bad rollout.
- Say what cannot be undone. If going back does not restore the data, test the recovery before the change.
