const BACKEND_UNAVAILABLE_STATUSES = new Set([408, 500, 502, 503, 504]);

export const isBackendUnavailableError = (error) => {
  const status = Number(error?.status);

  if (!Number.isFinite(status) || status === 0) {
    return true;
  }

  return BACKEND_UNAVAILABLE_STATUSES.has(status) || status >= 500;
};

export const classifyEssentialResults = (results) => {
  const rejectedResults = results.filter((result) => result.status === "rejected");

  if (rejectedResults.length === 0) {
    return { type: "available", error: null };
  }

  const backendFailure = rejectedResults.find((result) =>
    isBackendUnavailableError(result.reason)
  );

  if (backendFailure) {
    return { type: "maintenance", error: backendFailure.reason };
  }

  return { type: "request-error", error: rejectedResults[0].reason };
};

export const loadEssentialResources = async (requestFactories) => {
  const results = await Promise.allSettled(
    requestFactories.map((requestResource) => requestResource())
  );

  return {
    ...classifyEssentialResults(results),
    results,
  };
};
