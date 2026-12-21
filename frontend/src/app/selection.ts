import type { Catalog, ListedDoc, Doc } from "../shared/api";
import { tabs } from "../pages";

// The current /dashboard response contains the entire document list.
export function resolveSelection(
  data: Catalog | undefined,
  hash: string,
  selected: string,
  run: string,
) {
  const [section, docId] = hash.split("/");
  const inReview = section === "review" || section === "history";
  const isTool = ["docs", "jobs", "exports"].includes(section);
  const isTab = tabs.some(([name]) => section === name);
  const hasTarget = inReview || (isTab && docId !== undefined);
  const requested = hasTarget ? docId : selected;
  const documents = data?.documents ?? [];
  const match = requested && documents.find((d) => d.id === requested);
  // Retain the last run for the picker, without opening its previous document.
  const current =
    (match && match.run) ||
    documents.find((d) => d.id === selected)?.run ||
    run ||
    documents[0]?.run ||
    data?.runs[0]?.id ||
    "";
  const docs = documents.filter((d) => d.run === current);

  // A detail GET can record exposure. Only an unselected dashboard may pick a default.
  const jobLink = /^jobs\/[a-zA-Z0-9_-]{1,80}$/.test(hash);
  const unsupported =
    !inReview && !isTab && !jobLink && !(isTool && docId === undefined);
  const blocked = unsupported || ((hasTarget || !!selected) && !match);
  const chosen = blocked
    ? undefined
    : match ||
      (isTool
        ? undefined
        : [...docs].sort(
            (a, b) => a.company.localeCompare(b.company) || b.year - a.year,
          )[0]);
  return {
    current,
    docs,
    chosen,
    blocked,
    inReview,
    isTool: isTool && !unsupported,
    hasTarget,
  };
}

export function sameDocument(expected: ListedDoc, actual: Doc) {
  return (
    !!expected.source_id &&
    expected.id === actual?.id &&
    expected.run === actual.run &&
    expected.company === actual.company &&
    expected.year === actual.year &&
    expected.source_id === actual.source_id
  );
}
