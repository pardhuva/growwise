import { useEffect } from "react";
import { useLocation, useNavigationType } from "react-router-dom";

/** Open each new page at its top. Back and Forward keep their position. */
export default function ScrollToTop() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();

  useEffect(() => {
    if (navigationType !== "POP") document.documentElement.scrollTop = 0;
  }, [pathname, navigationType]);

  return null;
}
