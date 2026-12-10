/* Generated from schema/v1/editions.json by `npm run types`. Do not edit. */

/**
 * Every published edition, newest first, written to `editions.json`.
 */
export interface EditionsIndex {
  schema_version: 1;
  /**
   * The configured ready time as HH:MM, for the 'No editions yet' message.
   */
  ready_time: string;
  editions: EditionEntry[];
}
export interface EditionEntry {
  date: string;
  story_count: number;
}
