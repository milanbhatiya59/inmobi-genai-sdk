import { SidebandAd } from "./types";

/**
 * Scan a rendered DOM container for ad content.
 * Returns the subset of ads whose headline text appears in the container's
 * visible text content -- confirming the ad was actually displayed to the user.
 */
export function scanDomForAds(
  container: HTMLElement,
  ads: SidebandAd[]
): SidebandAd[] {
  const text = container.textContent ?? "";
  return ads.filter((ad) => text.includes(ad.headline));
}
