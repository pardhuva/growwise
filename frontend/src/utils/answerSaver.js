const RETRY_DELAY_MS = 4000;

/**
 * Sends changed answers to the server, one request at a time so an older
 * answer can never arrive after a newer one. Failed saves are tried again
 * unless the server refused them.
 *
 * `send` receives a Map of question id to answer. `onStatus` receives
 * "saving", "saved", "retrying" or "refused", and the error for a refusal.
 */
export function createAnswerSaver({ send, onStatus }) {
  let unsaved = new Map();
  let timer = null;
  let isSending = false;
  let isPaused = false;
  let isRefused = false;
  let isClosed = false;

  const schedule = (delay) => {
    clearTimeout(timer);
    timer = setTimeout(sendUnsaved, delay);
  };

  async function sendUnsaved() {
    clearTimeout(timer);
    if (isSending || isPaused || isRefused || unsaved.size === 0) return;

    const batch = unsaved;
    unsaved = new Map();
    isSending = true;
    onStatus("saving");
    try {
      await send(batch);
      isSending = false;
      if (unsaved.size > 0) sendUnsaved();
      else onStatus("saved");
    } catch (error) {
      isSending = false;
      // Answers changed while sending are newer than the ones that failed.
      unsaved = new Map([...batch, ...unsaved]);
      const code = error?.response?.status;
      if (code >= 400 && code < 500) {
        isRefused = true;
        if (!isPaused) onStatus("refused", error);
      } else if (!isClosed) {
        onStatus("retrying");
        schedule(RETRY_DELAY_MS);
      }
    }
  }

  return {
    change(questionId, answer, delay = 0) {
      unsaved.set(questionId, answer);
      // "Saved" must not stay on screen while this answer waits.
      if (!isRefused) onStatus("saving");
      schedule(delay);
    },
    /** Stop saving while the answers are being submitted. */
    pause() {
      isPaused = true;
    },
    resume() {
      isPaused = false;
      sendUnsaved();
    },
    hasUnsaved: () => !isRefused && (isSending || unsaved.size > 0),
    /** Send what is left once, then stop trying. */
    close() {
      isClosed = true;
      sendUnsaved();
    },
  };
}
