package com.hiring.service;

import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.apache.poi.hwpf.HWPFDocument;
import org.apache.poi.hwpf.extractor.WordExtractor;
import org.apache.poi.xwpf.extractor.XWPFWordExtractor;
import org.apache.poi.xwpf.usermodel.XWPFDocument;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.text.Normalizer;

@Service
public class ParserService {
    private static final Logger log = LoggerFactory.getLogger(ParserService.class);
    private final PythonClientService pythonClient;

    public ParserService(PythonClientService pythonClient) {
        this.pythonClient = pythonClient;
    }

    public String parseDocument(File file) {
        String ext = getFileExtension(file);
        String rawText = "";

        try {
            if ("pdf".equalsIgnoreCase(ext)) {
                rawText = parsePdf(file);
            } else if ("docx".equalsIgnoreCase(ext)) {
                rawText = parseDocx(file);
            } else if ("doc".equalsIgnoreCase(ext)) {
                rawText = parseDoc(file);
            } else {
                log.warn("Unsupported file format for parsing: {}", file.getName());
                return null;
            }
        } catch (Exception e) {
            log.error("Failed to parse document: {}. Error: {}", file.getName(), e.getMessage(), e);
            if ("pdf".equalsIgnoreCase(ext)) {
                log.info("Attempting OCR fallback due to PDF parsing exception.");
                return pythonClient.runOCR(file);
            }
            return null;
        }

        if ("pdf".equalsIgnoreCase(ext) && isPoorQualityText(rawText)) {
            log.warn("PDF parser returned low-quality or empty text for {}. Triggering PaddleOCR fallback...", file.getName());
            String ocrText = pythonClient.runOCR(file);
            if (ocrText != null && !ocrText.trim().isEmpty()) {
                return cleanText(ocrText);
            }
        }

        return cleanText(rawText);
    }

    private String parsePdf(File file) throws IOException {
        try (PDDocument document = PDDocument.load(file)) {
            if (document.isEncrypted()) {
                log.warn("PDF is encrypted: {}. Attempting extraction without password.", file.getName());
            }
            PDFTextStripper stripper = new PDFTextStripper();
            return stripper.getText(document);
        }
    }

    private String parseDocx(File file) throws IOException {
        try (FileInputStream fis = new FileInputStream(file);
             XWPFDocument doc = new XWPFDocument(fis);
             XWPFWordExtractor extractor = new XWPFWordExtractor(doc)) {
            return extractor.getText();
        }
    }

    private String parseDoc(File file) throws IOException {
        try (FileInputStream fis = new FileInputStream(file);
             HWPFDocument doc = new HWPFDocument(fis);
             WordExtractor extractor = new WordExtractor(doc)) {
            return extractor.getText();
        }
    }

    private boolean isPoorQualityText(String text) {
        if (text == null || text.trim().isEmpty()) {
            return true;
        }
        String trimmed = text.trim();
        if (trimmed.length() < 300) {
            return true;
        }
        long lettersOrSpaces = trimmed.chars()
                .filter(c -> Character.isLetter(c) || Character.isWhitespace(c))
                .count();
        double ratio = (double) lettersOrSpaces / trimmed.length();
        return ratio < 0.60;
    }

    public String cleanText(String text) {
        if (text == null) return "";

        String normalized = Normalizer.normalize(text, Normalizer.Form.NFC);
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n");

        normalized = normalized.replaceAll("(?i)\\bpage\\s+\\d+(\\s+of\\s+\\d+)?\\b", "");
        normalized = normalized.replaceAll("(?m)^\\s*\\d+\\s*/\\s*\\d+\\s*$", "");

        normalized = normalized.replaceAll("[ \t]+", " ");
        normalized = normalized.replaceAll("\n{3,}", "\n\n");
        normalized = normalized.replaceAll("(?m)^\\s*-\\s*\\d+\\s*-\\s*$", "");

        return normalized.trim();
    }

    private String getFileExtension(File file) {
        String name = file.getName();
        int lastIdx = name.lastIndexOf('.');
        if (lastIdx == -1) return "";
        return name.substring(lastIdx + 1);
    }
}
