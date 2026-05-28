package com.hiring.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hiring.model.EmailFingerprint;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import jakarta.annotation.PostConstruct;
import java.io.File;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

@Service
public class DuplicateDetector {
    private static final Logger log = LoggerFactory.getLogger(DuplicateDetector.class);
    private static final String PROCESSED_EMAILS_PATH = "data/processed/processed_emails.json";
    
    private final ObjectMapper mapper = new ObjectMapper();
    private Map<String, EmailFingerprint> processedFingerprints = new HashMap<>();

    @PostConstruct
    public void init() {
        loadFingerprints();
    }

    public synchronized void loadFingerprints() {
        File file = new File(PROCESSED_EMAILS_PATH);
        if (!file.exists()) {
            log.info("No existing email fingerprint file found. Starting fresh.");
            processedFingerprints = new HashMap<>();
            return;
        }

        try {
            processedFingerprints = mapper.readValue(file, new TypeReference<Map<String, EmailFingerprint>>() {});
            log.info("Loaded {} processed email fingerprints from {}", processedFingerprints.size(), PROCESSED_EMAILS_PATH);
        } catch (IOException e) {
            log.error("Failed to load processed email fingerprints: {}", e.getMessage(), e);
            processedFingerprints = new HashMap<>();
        }
    }

    public synchronized boolean isDuplicate(EmailFingerprint fingerprint) {
        String key = fingerprint.generateKey();
        boolean duplicate = processedFingerprints.containsKey(key);
        if (duplicate) {
            log.debug("Duplicate detected for attachment: {} with size: {}", fingerprint.getFilename(), fingerprint.getSize());
        }
        return duplicate;
    }

    public synchronized void markAsProcessed(EmailFingerprint fingerprint) {
        String key = fingerprint.generateKey();
        processedFingerprints.put(key, fingerprint);
        saveFingerprints();
    }

    private synchronized void saveFingerprints() {
        File file = new File(PROCESSED_EMAILS_PATH);
        file.getParentFile().mkdirs();
        try {
            mapper.writerWithDefaultPrettyPrinter().writeValue(file, processedFingerprints);
            log.debug("Saved email fingerprints to {}", PROCESSED_EMAILS_PATH);
        } catch (IOException e) {
            log.error("Failed to save processed email fingerprints: {}", e.getMessage(), e);
        }
    }
}
