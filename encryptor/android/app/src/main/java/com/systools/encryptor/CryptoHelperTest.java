package com.systools.encryptor;

import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.MessageDigest;

/**
 * JVM-side compat test for CryptoHelper.
 * Verifies:
 *  1) CryptoHelper self roundtrip (ASCII + Chinese + special chars).
 *  2) CryptoHelper.encrypt output is OpenSSL-format (Salted__ + base64).
 *  3) Cross-direction: reference implementation (mirror of CryptoJS/OpenSSL)
 *     encrypt -> CryptoHelper.decrypt, and vice versa.
 *  4) Wrong key fails.
 */
public class CryptoHelperTest {

    // Reference mirror of CryptoJS.AES.encrypt(plain, pass): OpenSSL EVP_BytesToKey MD5,
    // AES-256-CBC, PKCS5Padding, "Salted__" envelope. Same algorithm as CryptoHelper.
    static byte[] refEncrypt(String plain, String pass, byte[] salt) throws Exception {
        byte[] keyIv = evpBytesToKey(pass.getBytes(StandardCharsets.UTF_8), salt);
        byte[] key = Arrays.copyOfRange(keyIv, 0, 32);
        byte[] iv = Arrays.copyOfRange(keyIv, 32, 48);
        Cipher c = Cipher.getInstance("AES/CBC/PKCS5Padding");
        c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new IvParameterSpec(iv));
        byte[] ct = c.doFinal(plain.getBytes(StandardCharsets.UTF_8));
        byte[] magic = "Salted__".getBytes(StandardCharsets.US_ASCII);
        byte[] out = new byte[magic.length + salt.length + ct.length];
        System.arraycopy(magic, 0, out, 0, magic.length);
        System.arraycopy(salt, 0, out, magic.length, salt.length);
        System.arraycopy(ct, 0, out, magic.length + salt.length, ct.length);
        return out;
    }

    static String refDecrypt(byte[] raw, String pass) throws Exception {
        byte[] magic = "Salted__".getBytes(StandardCharsets.US_ASCII);
        if (raw.length < magic.length + 8) {
            return null;
        }
        byte[] salt = Arrays.copyOfRange(raw, magic.length, magic.length + 8);
        byte[] ct = Arrays.copyOfRange(raw, magic.length + 8, raw.length);
        byte[] keyIv = evpBytesToKey(pass.getBytes(StandardCharsets.UTF_8), salt);
        byte[] key = Arrays.copyOfRange(keyIv, 0, 32);
        byte[] iv = Arrays.copyOfRange(keyIv, 32, 48);
        Cipher c = Cipher.getInstance("AES/CBC/PKCS5Padding");
        c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new IvParameterSpec(iv));
        return new String(c.doFinal(ct), StandardCharsets.UTF_8);
    }

    static byte[] evpBytesToKey(byte[] pass, byte[] salt) throws Exception {
        MessageDigest md5 = MessageDigest.getInstance("MD5");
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

    public static void main(String[] args) throws Exception {
        int passCount = 0;
        String[] keys = {
            "s3cr3t-key",
            "my-key with spaces !@#$%^&*()",
            "龙族师门2026" // Chinese passphrase
        };
        String[] plains = {
            "MyPassword123!",
            "hello world",
            "机密内容：账号 admin，密码 p@ssw0rd 中文测试", // Chinese content
            "{\"user\":\"zhuxi\",\"pwd\":\"123456\"}"
        };

        for (String key : keys) {
            for (String plain : plains) {
                // 1) Self roundtrip
                String c1 = CryptoHelper.encrypt(plain, key);
                String r1 = CryptoHelper.decrypt(c1, key);
                if (r1 == null || !r1.equals(plain)) {
                    throw new IllegalStateException("SELF FAIL: key=" + key + " plain=" + plain);
                }
                passCount++;

                // 2) Format check: Salted__ + base64
                byte[] raw = Base64.getDecoder().decode(c1);
                String magic = new String(raw, 0, 8, StandardCharsets.US_ASCII);
                if (!magic.equals("Salted__")) {
                    throw new IllegalStateException("FORMAT FAIL: missing Salted__ magic");
                }
                passCount++;

                // 3) Ref encrypt -> CryptoHelper decrypt (web -> android)
                byte[] salt = new byte[8];
                new SecureRandom().nextBytes(salt);
                String webCipher = Base64.getEncoder().encodeToString(refEncrypt(plain, key, salt));
                String r2 = CryptoHelper.decrypt(webCipher, key);
                if (r2 == null || !r2.equals(plain)) {
                    throw new IllegalStateException("WEB->ANDROID FAIL: key=" + key);
                }
                passCount++;

                // 4) CryptoHelper encrypt -> ref decrypt (android -> web)
                String r3 = refDecrypt(Base64.getDecoder().decode(c1), key);
                if (r3 == null || !r3.equals(plain)) {
                    throw new IllegalStateException("ANDROID->WEB FAIL: key=" + key);
                }
                passCount++;
            }
        }

        // 5) Wrong key must fail
        String cw = CryptoHelper.encrypt("secret data", "correct-key");
        String rw = CryptoHelper.decrypt(cw, "wrong-key");
        if (rw != null) {
            throw new IllegalStateException("WRONG-KEY FAIL");
        }
        passCount++;

        System.out.println("ALL " + passCount + " COMPAT TESTS PASSED");
    }
}
