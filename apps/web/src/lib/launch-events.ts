import {
  contractVersion,
  isLaunchEventContract,
  type LaunchEventContract,
  type LaunchEventName,
  type UsefulnessRating,
} from "@resolvelab/contracts";

export function launchEvent(
  eventName: LaunchEventName,
  rating: UsefulnessRating | null = null,
): LaunchEventContract {
  const event: LaunchEventContract = {
    contract_version: contractVersion,
    event_name: eventName,
    rating,
  };
  if (!isLaunchEventContract(event)) {
    throw new Error("Invalid launch event");
  }
  return event;
}

export async function trackLaunchEvent(
  eventName: LaunchEventName,
  rating: UsefulnessRating | null = null,
): Promise<boolean> {
  try {
    const response = await fetch("/api/events", {
      body: JSON.stringify(launchEvent(eventName, rating)),
      cache: "no-store",
      credentials: "same-origin",
      headers: { "content-type": "application/json" },
      keepalive: true,
      method: "POST",
    });
    return response.ok;
  } catch {
    return false;
  }
}
