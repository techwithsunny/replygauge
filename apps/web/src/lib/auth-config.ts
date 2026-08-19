import { betterAuth } from "better-auth";
import { jwt } from "better-auth/plugins";
import { Pool } from "pg";

import { createVerificationEmailSender } from "./verification-email";

const THIRTY_DAYS_SECONDS = 60 * 60 * 24 * 30;

type AuthGlobals = typeof globalThis & {
  resolvelabAuth?: ReturnType<typeof createResolveLabAuth>;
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

export function createResolveLabAuth() {
  const baseURL = requiredEnvironment("BETTER_AUTH_URL");
  const environment = process.env.RESOLVELAB_ENVIRONMENT ?? "development";
  const isProduction = environment === "production";
  const sendVerificationEmail = createVerificationEmailSender(environment);

  return betterAuth({
    appName: "ResolveLab",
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
      expiresIn: 3_600,
      sendOnSignIn: true,
      sendOnSignUp: true,
      sendVerificationEmail: ({ user, url }) =>
        sendVerificationEmail({ recipient: user.email, verificationUrl: url }),
    },
    secret: requiredEnvironment("BETTER_AUTH_SECRET"),
    trustedOrigins: [baseURL],
    advanced: {
      cookiePrefix: "resolvelab",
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
        "/send-verification-email": { max: 3, window: 300 },
      },
    },
    plugins: [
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

export function getAuth(): ReturnType<typeof createResolveLabAuth> {
  const shared = globalThis as AuthGlobals;
  if (!shared.resolvelabAuth) {
    shared.resolvelabAuth = createResolveLabAuth();
  }
  return shared.resolvelabAuth;
}
