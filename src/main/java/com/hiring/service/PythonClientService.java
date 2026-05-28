package com.hiring.service;

import com.hiring.config.SystemConfig;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;

import java.io.File;
import java.util.Map;

@Service
public class PythonClientService {
    private static final Logger log = LoggerFactory.getLogger(PythonClientService.class);
    
    private final SystemConfig systemConfig;
    private final RestTemplate restTemplate = new RestTemplate();

    public PythonClientService(SystemConfig systemConfig) {
        this.systemConfig = systemConfig;
    }

    private String getPythonBaseUrl() {
        return "http://localhost:8082";
    }

    public void processResume(String candidateId, String filePath) {
        String url = getPythonBaseUrl() + "/candidates/process";
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        Map<String, String> body = Map.of(
            "candidate_id", candidateId,
            "file_path", filePath
        );

        HttpEntity<Map<String, String>> request = new HttpEntity<>(body, headers);
        try {
            log.info("Sending candidate {} to Python service for AI parsing and scoring...", candidateId);
            ResponseEntity<String> response = restTemplate.postForEntity(url, request, String.class);
            if (response.getStatusCode().is2xxSuccessful()) {
                log.info("Successfully processed candidate {} in Python Service. Response: {}", candidateId, response.getBody());
            } else {
                log.error("Failed to process candidate {} in Python Service. Status: {}", candidateId, response.getStatusCode());
            }
        } catch (Exception e) {
            log.error("Error communicating with Python Service for candidate {}: {}", candidateId, e.getMessage());
        }
    }

    public String runOCR(File pdfFile) {
        String url = getPythonBaseUrl() + "/ocr";
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", new FileSystemResource(pdfFile));

        HttpEntity<MultiValueMap<String, Object>> requestEntity = new HttpEntity<>(body, headers);
        try {
            log.info("Triggering PaddleOCR fallback via Python service for scanned/poor PDF: {}", pdfFile.getName());
            @SuppressWarnings("rawtypes")
            ResponseEntity<Map> response = restTemplate.postForEntity(url, requestEntity, Map.class);
            if (response.getStatusCode().is2xxSuccessful() && response.getBody() != null) {
                String extractedText = (String) response.getBody().get("text");
                log.info("OCR successfully completed. Extracted {} characters.", extractedText != null ? extractedText.length() : 0);
                return extractedText;
            } else {
                log.error("OCR API failed with status code: {}", response.getStatusCode());
            }
        } catch (Exception e) {
            log.error("Error invoking OCR API for file {}: {}", pdfFile.getName(), e.getMessage(), e);
        }
        return null;
    }
}
