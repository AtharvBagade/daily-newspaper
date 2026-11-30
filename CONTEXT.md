# Daily Newspaper

A self-hosted service that publishes one personal engineering newspaper per day for a single reader, ranked by how well each story matches the reader's interests.

## Language

### Collecting

**Source**:
A developer community the system collects from: Hacker News, GitHub or Lobsters.
_Avoid_: Feed, site, provider

**Item**:
One post on one **Source**, such as a single Hacker News thread or a GitHub repository.
_Avoid_: Post (in code), entry, link

**Discussion**:
The comment thread for an **Item** on its **Source**. GitHub **Items** have none.
_Avoid_: Comments, thread

**Coverage window**:
The 24 hours of **Item** creation an **Edition** considers, ending at the **Ready time** minus the **Settle window**.

**Settle window**:
How old an **Item** must be before it is eligible, so its score and **Discussion** have matured.

**Items considered**:
Every **Item** collected in the **Coverage window** from the **Sources** that responded, before any filtering. It is the "posts" count in the **Editor line**.

### Selecting

**Story**:
One entry in an **Edition**, grouping every **Item** that links to the same page. A **Story** has one or more **Items**.
_Avoid_: Article, card (outside the renderer), post

**Interest profile**:
The reader's weighted list of interests, plus exclusions.

**Relevance**:
A 0–10 score for how well a **Story** matches the **Interest profile**. Any exclusion forces 0.
_Avoid_: Score (ambiguous with popularity), rating

**Matched interest**:
An interest from the **Interest profile** that a **Story** matches. A **Story** has zero or more.

**Popularity**:
How much attention an **Item** got on its **Source**: points, or stars gained in the last 24 hours on GitHub. It only breaks **Relevance** ties.

**Grounding**:
Which text a **Story**'s summary was written from: the article, the README, or the **Discussion** only. Set from what was actually fetched, never by the model.

### Publishing

**Edition**:
The newspaper for one date.
_Avoid_: Issue, paper (in code), digest

**Ready time**:
The time, in the reader's timezone, by which the day's **Edition** must be published.

**Tier**:
The visual size a **Story** is set at, decided by its **Relevance**: A (9–10), B (7–8), C (anything published below 7).

**Editor line**:
The sentence under the date naming the leading **Matched interests** and counting **Stories**, **Items considered** and **Sources**.

## Example dialogue

> **Dev:** This HN thread links to a GitHub repo that's also trending. Is that two Stories?
> **Domain expert:** One Story with two Items. The source line shows the GitHub stars, and the only Discussion link is the HN one.
> **Dev:** It scored 4, and min relevance is 4. Which Tier?
> **Domain expert:** C. Anything published below 7 is C.
> **Dev:** And if the article couldn't be fetched?
> **Domain expert:** Then its Grounding is discussion-only, and the page says the summary comes from the comments.
