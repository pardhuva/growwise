import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import api from "../services/api";

// Unless a test says otherwise, nobody is signed in and nothing uses the network.
api.defaults.adapter = async (config) =>
  Promise.reject({
    response: { status: 401, data: { detail: "Could not validate credentials" } },
    config,
  });

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});
