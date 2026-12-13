package com.systools.encryptor;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * OpenSSL-compatible AES-256-CBC encryption, byte-for-byte interoperable
 * with the web version's CryptoJS.AES.encrypt(plain, passphrase).
 *
 * Format (OpenSSL "Salted__" envelope):
 *   Base64( "Salted__" || salt[8] || ciphertext )
 *
 * Key/IV derivation (CryptoJS default, identical to OpenSSL EVP_BytesToKey):
 *   key, iv = MD5(pass) || MD5(pass + prev_hash) ...  (2 blocks for AES-256)
 *   iterated only once (CryptoJS's default kdf), NOT PBKDF2.
 */
public final class CryptoHelper {

    private static final byte[] MAGIC = "Salted__".getBytes(StandardCharsets.US_ASCII);

    private CryptoHelper() {
    }

    /** Encrypt plaintext with passphrase. Returns OpenSSL-format Base64 string. */
    public static String encrypt(String plaintext, String passphrase) throws Exception {
        byte[] salt = new byte[8];
        new SecureRandom().nextBytes(salt);

        byte[] keyIv = evpBytesToKey(passphrase.getBytes(StandardCharsets.UTF_8), salt);
        byte[] key = Arrays.copyOfRange(keyIv, 0, 32);
        byte[] iv = Arrays.copyOfRange(keyIv, 32, 48);

        Cipher cipher = Cipher.getInstance("AES/CBC/PKCS5Padding");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new IvParameterSpec(iv));

        byte[] ct = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));

        byte[] out = new byte[MAGIC.length + salt.length + ct.length];
        System.arraycopy(MAGIC, 0, out, 0, MAGIC.length);
        System.arraycopy(salt, 0, out, MAGIC.length, salt.length);
        System.arraycopy(ct, 0, out, MAGIC.length + salt.length, ct.length);

        return Base64.getEncoder().encodeToString(out);
    }

    /** Decrypt an OpenSSL-format Base64 string with passphrase. Returns plaintext or null. */
    public static String decrypt(String cipherTextB64, String passphrase) {
        try {
            byte[] raw = Base64.getDecoder().decode(cipherTextB64);
            if (raw.length < MAGIC.length + 8) {
                return null;
            }
            // Accept both "Salted__" envelope and bare ciphertext (IV from first 16 bytes).
            byte[] salt;
            byte[] ct;
            if (startsWith(raw, MAGIC)) {
                salt = Arrays.copyOfRange(raw, MAGIC.length, MAGIC.length + 8);
                ct = Arrays.copyOfRange(raw, MAGIC.length + 8, raw.length);
            } else {
                salt = new byte[8];
                ct = raw;
            }

            byte[] keyIv = evpBytesToKey(passphrase.getBytes(StandardCharsets.UTF_8), salt);
            byte[] key = Arrays.copyOfRange(keyIv, 0, 32);
            byte[] iv;
            if (startsWith(raw, MAGIC)) {
                iv = Arrays.copyOfRange(keyIv, 32, 48);
            } else {
                // Bare mode: first 16 bytes of ciphertext are the IV.
                iv = Arrays.copyOfRange(ct, 0, 16);
                ct = Arrays.copyOfRange(ct, 16, ct.length);
            }

            Cipher cipher = Cipher.getInstance("AES/CBC/PKCS5Padding");
            cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new IvParameterSpec(iv));
            byte[] pt = cipher.doFinal(ct);
            return new String(pt, StandardCharsets.UTF_8);
        } catch (Exception e) {
            return null;
        }
    }

    /**
     * CryptoJS/OpenSSL EVP_BytesToKey: D_i = MD5(D_(i-1) + pass + salt).
     * Two rounds for AES-256 => 48 bytes (32 key + 16 iv).
     */
    private static byte[] evpBytesToKey(byte[] pass, byte[] salt) {
        MessageDigest md5;
        try {
            md5 = MessageDigest.getInstance("MD5");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        byte[] result = new byte[48];
        byte[] prev = new byte[0];
        int written = 0;
        while (written < 48) {
            md5.reset();
            md5.update(prev);
            md5.update(pass);
            md5.update(salt);
            prev = md5.digest();
            System.arraycopy(prev, 0, result, written, Math.min(prev.length, 48 - written));
            written += prev.length;
        }
        return result;
    }

    private static boolean startsWith(byte[] data, byte[] prefix) {
        if (data.length < prefix.length) {
            return false;
        }
        for (int i = 0; i < prefix.length; i++) {
            if (data[i] != prefix[i]) {
                return false;
            }
        }
        return true;
    }
}
