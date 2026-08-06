import axios from "axios";
import { load } from "cheerio";
import { URL, URLSearchParams } from "url";
import config from "./config/config";

const requestHeaders = {
  Accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
  "Accept-Language": "en-US,en;q=0.9",
  "Cache-Control": "no-cache",
  Pragma: "no-cache",
  Referer: "https://www.xvideos.com/",
  "User-Agent":
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
};

const retryableStatusCodes = new Set([408, 425, 429, 500, 502, 503, 504]);
const retryableErrorCodes = new Set([
  "ECONNABORTED",
  "ECONNRESET",
  "EPIPE",
  "ETIMEDOUT",
  "ENOTFOUND",
  "EAI_AGAIN",
]);

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

abstract class BaseScraper {
  base_url: string;

  constructor() {
    this.base_url = config.getBaseUrl();
  }
  abstract scrape(
    endpoint: string,
    params: Record<string, any>,
  ): Promise<string>;
  async getSoup(
    endpoint: string,
    params: Record<string, any>,
  ): Promise<string> {
    params = new URLSearchParams(params);
    let fullUrl = new URL(endpoint, this.base_url).toString();
    fullUrl += "?" + params.toString();

    try {
      const response = await this.getWithRetries(fullUrl);
      return load(response.data).html();
    } catch (err) {
      throw new Error("Unexpected error: " + err);
    }
  }

  private async getWithRetries(fullUrl: string) {
    const attempts = 3;
    let lastError: unknown;

    for (let attempt = 1; attempt <= attempts; attempt += 1) {
      try {
        const response = await axios.get(fullUrl, {
          headers: requestHeaders,
          maxRedirects: 5,
          timeout: 20000,
          validateStatus: () => true,
        });

        if (response.status >= 200 && response.status < 300) {
          return response;
        }

        if (
          !retryableStatusCodes.has(response.status) ||
          attempt === attempts
        ) {
          throw new Error(`Upstream returned HTTP ${response.status}`);
        }
      } catch (error: any) {
        lastError = error;

        if (
          error?.message?.startsWith("Upstream returned HTTP") ||
          !retryableErrorCodes.has(error?.code) ||
          attempt === attempts
        ) {
          throw error;
        }
      }

      await sleep(250 * attempt);
    }

    throw lastError;
  }
}

export default BaseScraper;
