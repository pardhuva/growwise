export function getApiErrorMessage(error, fallbackMessage = "Something went wrong. Please try again.") {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => item?.msg || item?.message)
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join(" ");
    }
  }

  if (!error?.response && error?.message) {
    return "Unable to reach the server. Check your connection and try again.";
  }

  return fallbackMessage;
}

export function isRequestCanceled(error) {
  return Boolean(
    error &&
      (error.code === "ERR_CANCELED" ||
        error.name === "CanceledError" ||
        error.name === "AbortError")
  );
}
