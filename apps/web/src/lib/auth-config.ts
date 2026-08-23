import { betterAuth } from "better-auth";
import { emailOTP, jwt } from "better-auth/plugins";
import { Pool } from "pg";

import { createVerificationOtpEmailSender } from "./verification-email";

const THIRTY_DAYS_SECONDS = 60 * 60 * 24 * 30;

type AuthGlobals = typeof globalThis & {
  resolvelabAuth?: ReturnType<typeof createReplyGaugeAuth>;
  resolvelabAuthPool?: Pool;
};

function requiredEnvironment(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error(`${name} must be configured before authentication can start`);
  }
  return value;
}

function authPool(): Pool {
  const shared = globalThis as AuthGlobals;
  if (!shared.resolvelabAuthPool) {
    shared.resolvelabAuthPool = new Pool({
      application_name: "resolvelab-web-auth",
      connectionString: requiredEnvironment("RESOLVELAB_AUTH_DATABASE_URL"),
      max: 5,
      options: "-c search_path=auth",
    });
  }
  return shared.resolvelabAuthPool;
}

export function createReplyGaugeAuth() {
  const baseURL = requiredEnvironment("BETTER_AUTH_URL");
  const environment = process.env.RESOLVELAB_ENVIRONMENT ?? "development";
  const isProduction = environment === "production";
  const sendVerificationOtpEmail = createVerificationOtpEmailSender(environment);
  const googleClientId = process.env.GOOGLE_CLIENT_ID?.trim();
  const googleClientSecret = process.env.GOOGLE_CLIENT_SECRET?.trim();
  if (Boolean(googleClientId) !== Boolean(googleClientSecret)) {
    throw new Error("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be configured together");
  }

  return betterAuth({
    appName: "ReplyGauge",
    baseURL,
    database: authPool(),
    emailAndPassword: {
      enabled: true,
      maxPasswordLength: 128,
      minPasswordLength: 12,
      requireEmailVerification: true,
    },
    emailVerification: {
      autoSignInAfterVerification: true,
      sendOnSignIn: true,
      sendOnSignUp: true,
    },
    secret: requiredEnvironment("BETTER_AUTH_SECRET"),
    socialProviders:
      googleClientId && googleClientSecret
        ? { google: { clientId: googleClientId, clientSecret: googleClientSecret } }
        : undefined,
    trustedOrigins: [baseURL],
    advanced: {
      cookiePrefix: "replygauge",
      crossSubDomainCookies: { enabled: false },
      defaultCookieAttributes: {
        httpOnly: true,
        path: "/",
        sameSite: "lax",
        secure: isProduction,
      },
      disableCSRFCheck: false,
      disableOriginCheck: false,
      useSecureCookies: isProduction,
    },
    rateLimit: {
      enabled: true,
      max: 100,
      window: 60,
      customRules: {
        "/sign-in/email": { max: 10, window: 60 },
        "/sign-up/email": { max: environment === "test" ? 20 : 5, window: 300 },
        "/email-otp/send-verification-otp": { max: 3, window: 300 },
        "/email-otp/verify-email": { max: 10, window: 300 },
      },
    },
    plugins: [
      emailOTP({
        allowedAttempts: 3,
        expiresIn: 300,
        otpLength: 6,
        overrideDefaultEmailVerification: true,
        resendStrategy: "rotate",
        sendVerificationOnSignUp: true,
        sendVerificationOTP: ({ email, otp, type }) => {
          if (type !== "email-verification") return Promise.resolve();
          return sendVerificationOtpEmail({ otp, recipient: email });
        },
        storeOTP: "hashed",
      }),
      jwt({
        jwks: {
          gracePeriod: THIRTY_DAYS_SECONDS,
          jwksPath: "/jwks",
          keyPairConfig: { alg: "EdDSA", crv: "Ed25519" },
          rotationInterval: THIRTY_DAYS_SECONDS,
        },
        jwt: {
          audience: process.env.RESOLVELAB_AUTH_JWT_AUDIENCE ?? "resolvelab-api",
          definePayload: ({ user }) => ({ email_verified: user.emailVerified }),
          expirationTime: "15m",
          getSubject: ({ user }) => user.id,
          issuer: baseURL,
        },
      }),
    ],
    telemetry: { enabled: false },
  });
}

export function getAuth(): ReturnType<typeof createReplyGaugeAuth> {
  const shared = globalThis as AuthGlobals;
  if (!shared.resolvelabAuth) {
    shared.resolvelabAuth = createReplyGaugeAuth();
  }
  return shared.resolvelabAuth;
}
