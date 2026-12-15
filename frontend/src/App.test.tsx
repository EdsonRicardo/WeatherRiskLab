import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import App from "./App";

test("renders the Weather Risk Lab heading", () => {
  const markup = renderToStaticMarkup(<App />);

  expect(markup).toMatch(/<h1\b[^>]*>Weather Risk Lab<\/h1>/);
});
