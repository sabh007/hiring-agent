package com.hiring.model;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class EmailFingerprint {
    private String sender;
    private String subject;
    private String filename;
    private long size;
    private String sha256;
    private String timestamp;

    public String generateKey() {
        try {
            String rawString = sender + "|" + subject + "|" + filename + "|" + size + "|" + sha256;
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hashBytes = digest.digest(rawString.getBytes());
            StringBuilder sb = new StringBuilder();
            for (byte b : hashBytes) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new RuntimeException("SHA-256 algorithm not available", e);
        }
    }
}
