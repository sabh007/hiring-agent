package com.hiring.config;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import lombok.Data;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import jakarta.annotation.PostConstruct;
import java.io.File;
import java.io.IOException;
import java.util.Map;

@Data
@Component
public class SystemConfig {
    private static final Logger log = LoggerFactory.getLogger(SystemConfig.class);
    private static final String CONFIG_PATH = "data/config/system_config.json";

    @JsonProperty("vllm_base_url")
    private String vllmBaseUrl;

    @JsonProperty("llm_model")
    private String llmModel;

    @JsonProperty("embedding_model")
    private String embeddingModel;

    @JsonProperty("llm_temperature")
    private double llmTemperature;

    @JsonProperty("llm_max_tokens")
    private int llmMaxTokens;

    @JsonProperty("max_parallel_llm_requests")
    private int maxParallelLlmRequests;

    @JsonProperty("ocr_enabled")
    private boolean ocrEnabled;

    @JsonProperty("pop3_host")
    private String pop3Host;

    @JsonProperty("pop3_port")
    private int pop3Port;

    @JsonProperty("pop3_ssl")
    private boolean pop3Ssl;

    @JsonProperty("pop3_username")
    private String pop3Username;

    @JsonProperty("pop3_password")
    private String pop3Password;

    @JsonProperty("pop3_poll_interval_ms")
    private long pop3PollIntervalMs;

    @JsonProperty("scoring_weights")
    private Map<String, Integer> scoringWeights;

    @PostConstruct
    public void init() {
        loadConfig();
    }

    public synchronized void loadConfig() {
        File configFile = new File(CONFIG_PATH);
        if (!configFile.exists()) {
            log.warn("System config file not found at {}. Initializing with defaults.", CONFIG_PATH);
            // Default settings
            this.vllmBaseUrl = "http://localhost:8000/v1";
            this.llmModel = "google/gemma-2-4b-it";
            this.embeddingModel = "BAAI/bge-small-en-v1.5";
            this.llmTemperature = 0.1;
            this.llmMaxTokens = 2048;
            this.maxParallelLlmRequests = 2;
            this.ocrEnabled = true;
            this.pop3Host = "pop.example.com";
            this.pop3Port = 995;
            this.pop3Ssl = true;
            this.pop3Username = "recruiter@example.com";
            this.pop3Password = "password";
            this.pop3PollIntervalMs = 60000;
            this.scoringWeights = Map.of(
                "mandatory_skill_match", 40,
                "semantic_similarity", 25,
                "experience_match", 20,
                "domain_relevance", 10,
                "education_match", 5
            );
            saveConfig();
            return;
        }

        try {
            ObjectMapper mapper = new ObjectMapper();
            // Optional but good for safety: mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
            SystemConfig loaded = mapper.readValue(configFile, SystemConfig.class);
            this.vllmBaseUrl = loaded.vllmBaseUrl;
            this.llmModel = loaded.llmModel;
            this.embeddingModel = loaded.embeddingModel;
            this.llmTemperature = loaded.llmTemperature;
            this.llmMaxTokens = loaded.llmMaxTokens;
            this.maxParallelLlmRequests = loaded.maxParallelLlmRequests;
            this.ocrEnabled = loaded.ocrEnabled;
            this.pop3Host = loaded.pop3Host;
            this.pop3Port = loaded.pop3Port;
            this.pop3Ssl = loaded.pop3Ssl;
            this.pop3Username = loaded.pop3Username;
            this.pop3Password = loaded.pop3Password;
            this.pop3PollIntervalMs = loaded.pop3PollIntervalMs;
            this.scoringWeights = loaded.scoringWeights;
            log.info("System configuration loaded successfully from {}", CONFIG_PATH);
        } catch (IOException e) {
            log.error("Failed to load system config from {}. Error: {}", CONFIG_PATH, e.getMessage(), e);
        }
    }

    public synchronized void saveConfig() {
        File configFile = new File(CONFIG_PATH);
        configFile.getParentFile().mkdirs();
        try {
            ObjectMapper mapper = new ObjectMapper();
            mapper.writerWithDefaultPrettyPrinter().writeValue(configFile, this);
            log.info("System configuration saved successfully to {}", CONFIG_PATH);
        } catch (IOException e) {
            log.error("Failed to save system config to {}. Error: {}", CONFIG_PATH, e.getMessage(), e);
        }
    }
}
