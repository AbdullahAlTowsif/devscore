import { importSPKI, jwtVerify } from "jose";

import type { UserRole } from "@/types/auth";

export interface AccessTokenPayload {
  user_id: string;
  role: UserRole;
  email: string;
  name?: string;
  exp?: number;
}

let cachedKey: Promise<CryptoKey> | null = null;

function getPublicKey(): Promise<CryptoKey> | null {
  const raw = process.env.JWT_PUBLIC_KEY;
  if (!raw) {
    return null;
  }
  if (!cachedKey) {
    const pem = raw.replace(/\\n/g, "\n").trim();
    cachedKey = importSPKI(pem, "RS256");
  }
  return cachedKey;
}

/**
 * Verify an RS256 access token with the backend public key.
 * Returns null for a missing key, bad signature, or expired token.
 */
export async function verifyAccessToken(
  token: string
): Promise<AccessTokenPayload | null> {
  const keyPromise = getPublicKey();
  if (!keyPromise) {
    return null;
  }
  try {
    const key = await keyPromise;
    const { payload } = await jwtVerify(token, key, { algorithms: ["RS256"] });
    if (
      typeof payload.user_id !== "string" ||
      typeof payload.role !== "string" ||
      typeof payload.email !== "string"
    ) {
      return null;
    }
    return payload as unknown as AccessTokenPayload;
  } catch {
    return null;
  }
}
