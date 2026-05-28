package com.hiring.scheduler;

import com.hiring.config.SystemConfig;
import com.hiring.service.EmailIngestionService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

@Component
public class IngestionScheduler implements CommandLineRunner {
    private static final Logger log = LoggerFactory.getLogger(IngestionScheduler.class);
    
    private final EmailIngestionService ingestionService;
    private final SystemConfig systemConfig;

    public IngestionScheduler(EmailIngestionService ingestionService, SystemConfig systemConfig) {
        this.ingestionService = ingestionService;
        this.systemConfig = systemConfig;
    }

    @Override
    public void run(String... args) {
        Thread.ofVirtual().name("IngestionLoop").start(() -> {
            log.info("Started virtual-thread-based background Ingestion loop.");
            while (true) {
                try {
                    systemConfig.loadConfig();
                    
                    ingestionService.ingest();
                    
                    long sleepMs = systemConfig.getPop3PollIntervalMs();
                    if (sleepMs < 5000) {
                        sleepMs = 5000;
                    }
                    
                    log.debug("Ingestion loop sleeping for {} ms", sleepMs);
                    Thread.sleep(sleepMs);
                } catch (InterruptedException e) {
                    log.warn("Ingestion background loop was interrupted. Exiting.");
                    break;
                } catch (Exception e) {
                    log.error("Error in background Ingestion loop: {}", e.getMessage(), e);
                    try {
                        Thread.sleep(10000);
                    } catch (InterruptedException ex) {
                        break;
                    }
                }
            }
        });
    }
}
