export interface SidebandAd {
  ad_ref: string;
  headline: string;
  description: string;
  image_url: string | null;
  cta: string;
  destination_url: string;
  disclosure: string;
  beacon_url: string;
}

export interface AdMarker {
  ref: string;
  index: number;
}

export interface MatchedAd extends SidebandAd {
  marker: AdMarker;
}
