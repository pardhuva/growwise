import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";
import api from "../services/api";

// How long to wait for something to appear. The default of one second was too
// short when the computer was busy, mostly for the first page in a test file.
// Waiting ends as soon as it appears, so passing tests are no slower.
configure({ asyncUtilTimeout: 10_000 });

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
