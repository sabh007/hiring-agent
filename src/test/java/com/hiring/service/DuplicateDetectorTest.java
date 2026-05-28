package com.hiring.service;

import com.hiring.model.EmailFingerprint;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.File;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

public class DuplicateDetectorTest {

    private DuplicateDetector duplicateDetector;

    @BeforeEach
    public void setUp() {
        duplicateDetector = new DuplicateDetector();
        // Trigger manual loading to clean up memory
        duplicateDetector.init();
    }

    @Test
    public void testIsDuplicateAndMarkAsProcessed() {
        EmailFingerprint fp = EmailFingerprint.builder()
                .sender("recruiter@example.com")
                .subject("Resume Submission")
                .filename("candidate_alice.pdf")
                .size(1024)
                .sha256("dummy_sha256_hash_value_123")
                .timestamp("20260528_120000")
                .build();

        // 1. Fresh run: should NOT be a duplicate
        assertFalse(duplicateDetector.isDuplicate(fp), "Fresh fingerprint should not be flagged as duplicate");

        // 2. Mark as processed
        duplicateDetector.markAsProcessed(fp);

        // 3. Second run: SHOULD be a duplicate
        assertTrue(duplicateDetector.isDuplicate(fp), "Marked fingerprint should be flagged as duplicate");
    }

    @Test
    public void testDifferentFingerprintsAreNotDuplicates() {
        EmailFingerprint fp1 = EmailFingerprint.builder()
                .sender("recruiter@example.com")
                .subject("Resume Submission")
                .filename("candidate_alice.pdf")
                .size(1024)
                .sha256("hash1")
                .timestamp("20260528_120000")
                .build();

        EmailFingerprint fp2 = EmailFingerprint.builder()
                .sender("recruiter@example.com")
                .subject("Resume Submission")
                .filename("candidate_bob.pdf")
                .size(2048)
                .sha256("hash2")
                .timestamp("20260528_120000")
                .build();

        duplicateDetector.markAsProcessed(fp1);

        assertTrue(duplicateDetector.isDuplicate(fp1));
        assertFalse(duplicateDetector.isDuplicate(fp2), "Different fingerprints should not clash");
    }
}
