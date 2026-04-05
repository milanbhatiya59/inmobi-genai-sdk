import { AdMarker, MatchedAd, SidebandAd } from "./types";

const AD_MARKER_RE = /\$\$AD:([a-f0-9]{8})\$\$/g;

export function parseAdMarkers(text: string): AdMarker[] {
  const markers: AdMarker[] = [];
  let match: RegExpExecArray | null;
  while ((match = AD_MARKER_RE.exec(text)) !== null) {
    markers.push({ ref: match[1], index: match.index });
  }
  AD_MARKER_RE.lastIndex = 0;
  return markers;
}

export function matchAdsToMarkers(
  markers: AdMarker[],
  ads: SidebandAd[]
): MatchedAd[] {
  const adMap = new Map(ads.map((a) => [a.ad_ref, a]));
  const matched: MatchedAd[] = [];

  for (const marker of markers) {
    const ad = adMap.get(marker.ref);
    if (ad) {
      matched.push({ ...ad, marker });
    }
  }
  return matched;
}

export function stripAdMarkers(text: string): string {
  return text.replace(AD_MARKER_RE, "").replace(/\n{3,}/g, "\n\n").trim();
}
