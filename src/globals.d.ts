// Debug and test hooks the app puts on window (src/main.js), read by the headless scripts and devtests.
interface Window {
  __errors: string[];
  __game: any;
  __replayVerified: boolean | null;
}
