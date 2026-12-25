/* Generated from schema/v1/edition.json by `npm run types`. Do not edit. */

/**
 * One day's paper, written to `editions/<YYYY-MM-DD>.json`.
 */
export interface Edition {
  schema_version: 1;
  date: string;
  ready_at: string;
  generated_at: string;
  candidate_count: number;
  /**
   * @minItems 1
   */
  sources: string[];
  failed_sources: FailedSource[];
  interests: Interest[];
  /**
   * @maxItems 2
   */
  lean: string[];
  min_relevance: number;
  stories: Story[];
}
export interface FailedSource {
  name: string;
  attempts: number;
}
export interface Interest {
  name: string;
  color: "lavender" | "mint" | "blue" | "apricot" | "cyan" | "coral" | "rose" | "acid";
}
/**
 * A published story: the summary pass's content plus the fields code sets.
 */
export interface Story {
  title: string;
  summary: string;
  /**
   * @minItems 3
   * @maxItems 6
   */
  tags: string[];
  relevance: number;
  relevance_reason: string;
  matched_interest: string;
  rank: number;
  original_title: string;
  grounding: "article" | "readme" | "discussion_only";
  url: string | null;
  link_kind: "post" | "paper" | "postmortem" | "repository" | "discussion";
  image: Image | null;
  stars_gained: number | null;
  discussions: Discussion[];
}
export interface Image {
  url: string;
  alt: string;
}
export interface Discussion {
  source: string;
  url: string;
  comments: number;
  points: number;
}
