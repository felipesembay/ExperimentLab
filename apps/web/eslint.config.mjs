import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

/**
 * NFR-08 i18n lint: user-visible text must come from src/messages/*.json.
 * - react/jsx-no-literals forbids text children in JSX.
 * - no-restricted-syntax forbids literal accessible names/descriptions
 *   (aria-label, title, alt, placeholder, label…) which screen readers announce.
 */
const ACCESSIBLE_TEXT_ATTRIBUTES =
  "/^(aria-label|aria-description|aria-placeholder|aria-roledescription|aria-valuetext|alt|title|placeholder|label|mobileTitle|mobileDescription|closeLabel)$/";

const i18nRules = {
  "react/jsx-no-literals": [
    "error",
    { noStrings: true, ignoreProps: true, allowedStrings: [] },
  ],
  "no-restricted-syntax": [
    "error",
    {
      selector: `JSXAttribute[name.name=${ACCESSIBLE_TEXT_ATTRIBUTES}] > Literal[value=/[A-Za-z]/]`,
      message: "Accessible text must be localized: use next-intl messages.",
    },
    {
      selector: `JSXAttribute[name.name=${ACCESSIBLE_TEXT_ATTRIBUTES}] > JSXExpressionContainer > Literal[value=/[A-Za-z]/]`,
      message: "Accessible text must be localized: use next-intl messages.",
    },
    {
      selector: `JSXAttribute[name.name=${ACCESSIBLE_TEXT_ATTRIBUTES}] > JSXExpressionContainer > TemplateLiteral`,
      message: "Accessible text must be localized: use next-intl messages.",
    },
  ],
};

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/**/*.test.{ts,tsx}", "src/test/**"],
    rules: i18nRules,
  },
  globalIgnores([
    ".next/**",
    "out/**",
    "build/**",
    "coverage/**",
    "next-env.d.ts",
    "src/lib/api/schema.d.ts",
  ]),
]);

export default eslintConfig;
