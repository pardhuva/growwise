import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";

/**
 * Bring a section into view when the address ends in its id. The browser can't
 * do this itself, because sections appear only after their data has loaded.
 */
export function useScrollToHash(id, isReady) {
  const { hash } = useLocation();
  const ref = useRef(null);
  useEffect(() => {
    if (isReady && hash === `#${id}`) {
      ref.current?.scrollIntoView?.({ block: "start" });
    }
  }, [hash, id, isReady]);
  return ref;
}
