package com.hiring;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

import java.io.File;
import java.util.List;

@SpringBootApplication
public class HiringAgentApplication {
    private static final Logger log = LoggerFactory.getLogger(HiringAgentApplication.class);

    public static void main(String[] args) {
        initializeDirectories();
        SpringApplication.run(HiringAgentApplication.class, args);
    }

    private static void initializeDirectories() {
        List<String> directories = List.of(
            "data/inbox",
            "data/resumes",
            "data/parsed",
            "data/raw_text",
            "data/embeddings",
            "data/scores",
            "data/reports",
            "data/jds",
            "data/processed",
            "data/logs",
            "data/config"
        );

        log.info("Initializing system folder structures...");
        for (String dirPath : directories) {
            File dir = new File(dirPath);
            if (!dir.exists()) {
                if (dir.mkdirs()) {
                    log.info("Created system directory: {}", dirPath);
                } else {
                    log.error("Failed to create system directory: {}", dirPath);
                }
            }
        }
    }
}
