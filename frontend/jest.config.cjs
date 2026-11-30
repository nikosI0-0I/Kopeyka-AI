module.exports = {
  testEnvironment: "jsdom",
  transform: { "^.+\\.[jt]sx?$": "babel-jest" },
  setupFilesAfterEnv: ["<rootDir>/src/test/setup.js"],
  moduleNameMapper: {
    "^\\./appConfig$": "<rootDir>/src/test/config.js",
    "\\.(css)$": "<rootDir>/src/test/style.js",
  },
  testMatch: ["**/*.test.[jt]s?(x)"],
};
