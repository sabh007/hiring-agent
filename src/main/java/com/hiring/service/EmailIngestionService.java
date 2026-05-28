package com.hiring.service;

import com.hiring.config.SystemConfig;
import com.hiring.model.EmailFingerprint;
import com.hiring.model.ResumeDetectionResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import jakarta.mail.*;
import jakarta.mail.internet.MimeBodyPart;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.text.SimpleDateFormat;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

@Service
public class EmailIngestionService {
    private static final Logger log = LoggerFactory.getLogger(EmailIngestionService.class);

    private final SystemConfig systemConfig;
    private final DuplicateDetector duplicateDetector;
    private final ParserService parserService;
    private final PythonClientService pythonClient;
    private final ExecutorService executorService = Executors.newVirtualThreadPerTaskExecutor();

    public EmailIngestionService(SystemConfig systemConfig, 
                                 DuplicateDetector duplicateDetector,
                                 ParserService parserService,
                                 PythonClientService pythonClient) {
        this.systemConfig = systemConfig;
        this.duplicateDetector = duplicateDetector;
        this.parserService = parserService;
        this.pythonClient = pythonClient;
    }

    public synchronized void ingest() {
        log.info("Starting ingestion cycle...");
        // 1. Attempt POP3 Email Ingestion
        boolean emailSuccess = false;
        if (isValidPop3Config()) {
            emailSuccess = ingestEmails();
        } else {
            log.info("POP3 credentials not configured or default placeholder used. Skipping POP3 polling.");
        }

        // 2. Local Inbox Folder Scan (Fallback/Demo Ingestion)
        ingestLocalInbox();
    }

    private boolean isValidPop3Config() {
        String host = systemConfig.getPop3Host();
        String user = systemConfig.getPop3Username();
        return host != null && !host.isEmpty() && !"pop.example.com".equalsIgnoreCase(host)
                && user != null && !user.isEmpty() && !"recruiter@example.com".equalsIgnoreCase(user);
    }

    private boolean ingestEmails() {
        log.info("Connecting to POP3 Server: {} on port {}", systemConfig.getPop3Host(), systemConfig.getPop3Port());
        Properties properties = new Properties();
        properties.put("mail.pop3.host", systemConfig.getPop3Host());
        properties.put("mail.pop3.port", String.valueOf(systemConfig.getPop3Port()));
        
        if (systemConfig.isPop3Ssl()) {
            properties.put("mail.pop3.ssl.enable", "true");
            properties.put("mail.pop3.socketFactory.class", "javax.net.ssl.SSLSocketFactory");
            properties.put("mail.pop3.socketFactory.fallback", "false");
            properties.put("mail.pop3.socketFactory.port", String.valueOf(systemConfig.getPop3Port()));
        }

        Session emailSession = Session.getDefaultInstance(properties);
        Store store = null;
        Folder emailFolder = null;

        try {
            store = emailSession.getStore("pop3");
            store.connect(systemConfig.getPop3Host(), systemConfig.getPop3Username(), systemConfig.getPop3Password());

            emailFolder = store.getFolder("INBOX");
            emailFolder.open(Folder.READ_ONLY);

            Message[] messages = emailFolder.getMessages();
            log.info("Total messages found in POP3 inbox: {}", messages.length);

            for (Message message : messages) {
                processEmailMessage(message);
            }
            return true;
        } catch (Exception e) {
            log.error("Failed to fetch emails via POP3: {}", e.getMessage());
            return false;
        } finally {
            try {
                if (emailFolder != null && emailFolder.isOpen()) {
                    emailFolder.close(false);
                }
                if (store != null) {
                    store.close();
                }
            } catch (Exception ex) {
                log.error("Error closing POP3 connection: {}", ex.getMessage());
            }
        }
    }

    private void processEmailMessage(Message message) {
        try {
            String from = message.getFrom()[0].toString();
            String subject = message.getSubject();
            Date sentDate = message.getSentDate();
            String timestamp = sentDate != null ? new SimpleDateFormat("yyyyMMdd_HHmmss").format(sentDate) : "unknown";

            log.info("Checking email from: {}, Subject: {}", from, subject);

            if (message.isMimeType("multipart/*")) {
                Multipart multipart = (Multipart) message.getContent();
                for (int i = 0; i < multipart.getCount(); i++) {
                    BodyPart bodyPart = multipart.getBodyPart(i);
                    if (Part.ATTACHMENT.equalsIgnoreCase(bodyPart.getDisposition()) || 
                        (bodyPart.getFileName() != null && !bodyPart.getFileName().trim().isEmpty())) {
                        
                        String filename = bodyPart.getFileName();
                        long size = bodyPart.getSize();
                        
                        byte[] bytes = getBytesFromInputStream(bodyPart.getInputStream());
                        String sha256 = computeSha256(bytes);

                        EmailFingerprint fingerprint = EmailFingerprint.builder()
                                .sender(from)
                                .subject(subject)
                                .filename(filename)
                                .size(size)
                                .sha256(sha256)
                                .timestamp(timestamp)
                                .build();

                        if (duplicateDetector.isDuplicate(fingerprint)) {
                            log.info("Skipping duplicate email attachment: {}", filename);
                            continue;
                        }

                        // Save attachment to local inbox
                        File inboxDir = new File("data/inbox");
                        inboxDir.mkdirs();
                        File tempFile = new File(inboxDir, filename);
                        try (FileOutputStream fos = new FileOutputStream(tempFile)) {
                            fos.write(bytes);
                        }

                        duplicateDetector.markAsProcessed(fingerprint);
                        log.info("Saved POP3 attachment: {} ({} bytes) to data/inbox/", filename, size);
                    }
                }
            }
        } catch (Exception e) {
            log.error("Failed to process email message: {}", e.getMessage(), e);
        }
    }

    private void ingestLocalInbox() {
        File inboxDir = new File("data/inbox");
        if (!inboxDir.exists()) {
            inboxDir.mkdirs();
            return;
        }

        File[] files = inboxDir.listFiles();
        if (files == null || files.length == 0) {
            log.debug("No files found in data/inbox.");
            return;
        }

        log.info("Scanning data/inbox/ for resumes. Found {} items.", files.length);

        for (File file : files) {
            if (file.isDirectory()) {
                continue;
            }

            // Extract ZIP files if any
            String ext = getFileExtension(file);
            if ("zip".equalsIgnoreCase(ext)) {
                log.info("Unpacking ZIP archive: {}", file.getName());
                unzip(file, inboxDir);
                moveProcessedFile(file);
                continue;
            }

            // Process single resume file
            if (isResumeFormat(ext)) {
                executorService.submit(() -> processInboxFile(file));
            } else {
                log.debug("Skipping non-resume file in inbox: {}", file.getName());
            }
        }
    }

    private void processInboxFile(File file) {
        try {
            // Apply heuristic checks to ensure it is actually a resume
            ResumeDetectionResult detectResult = detectResumeHeuristics(file);
            if (!detectResult.isResumeDetected()) {
                log.warn("File {} did not pass resume validation heuristics. Reasons: {}. Skipping.", file.getName(), detectResult.getDetectionReason());
                moveProcessedFile(file);
                return;
            }

            log.info("Processing resume {} -> Reasons matched: {}", file.getName(), detectResult.getDetectionReason());

            // Allocate a unique Candidate ID
            String candId = getNextCandidateId();
            String ext = getFileExtension(file);

            // Copy file to resumes directory
            File resumesDir = new File("data/resumes");
            resumesDir.mkdirs();
            File destResume = new File(resumesDir, candId + "." + ext);
            Files.copy(file.toPath(), destResume.toPath(), StandardCopyOption.REPLACE_EXISTING);

            // Generate clean text
            log.info("Parsing resume document: {}", destResume.getAbsolutePath());
            String cleanedText = parserService.parseDocument(destResume);

            if (cleanedText == null || cleanedText.trim().isEmpty()) {
                log.error("Could not parse or clean text from resume: {}", destResume.getName());
                moveProcessedFile(file);
                return;
            }

            // Save cleaned text file
            File rawTextDir = new File("data/raw_text");
            rawTextDir.mkdirs();
            File textFile = new File(rawTextDir, candId + ".txt");
            try (FileWriter writer = new FileWriter(textFile)) {
                writer.write(cleanedText);
            }

            log.info("Saved raw cleaned text to {}", textFile.getAbsolutePath());

            // Trigger Python processing asynchronously
            pythonClient.processResume(candId, destResume.getAbsolutePath());

            // Move the processed file out of the inbox
            moveProcessedFile(file);

        } catch (Exception e) {
            log.error("Failed to process local inbox file {}: {}", file.getName(), e.getMessage(), e);
        }
    }

    private void moveProcessedFile(File file) {
        File processedDir = new File("data/processed");
        processedDir.mkdirs();
        File dest = new File(processedDir, file.getName() + "_" + System.currentTimeMillis());
        if (file.renameTo(dest)) {
            log.debug("Moved processed file {} to data/processed", file.getName());
        } else {
            log.warn("Could not move processed file {} to data/processed. Deleting file.", file.getName());
            file.delete();
        }
    }

    private synchronized String getNextCandidateId() {
        File resumesDir = new File("data/resumes");
        if (!resumesDir.exists()) {
            resumesDir.mkdirs();
            return "cand_0001";
        }

        File[] files = resumesDir.listFiles();
        int maxIndex = 0;
        if (files != null) {
            for (File file : files) {
                String name = file.getName();
                if (name.startsWith("cand_") && name.contains(".")) {
                    try {
                        String idxStr = name.substring(5, name.indexOf('.'));
                        int val = Integer.parseInt(idxStr);
                        if (val > maxIndex) {
                            maxIndex = val;
                        }
                    } catch (Exception ignored) {}
                }
            }
        }
        return String.format("cand_%04d", maxIndex + 1);
    }

    private ResumeDetectionResult detectResumeHeuristics(File file) {
        ResumeDetectionResult result = new ResumeDetectionResult();
        String ext = getFileExtension(file);
        
        // 1. Check extension
        if (isResumeFormat(ext)) {
            result.setResumeDetected(true);
            result.addReason("valid_extension_" + ext);
        } else {
            result.addReason("invalid_extension_" + ext);
            return result; // Quick reject
        }

        // 2. Check filename keywords
        String name = file.getName().toLowerCase();
        String[] keywords = {"resume", "cv", "profile", "candidate", "developer", "engineer", "biodata"};
        boolean keywordMatch = false;
        for (String kw : keywords) {
            if (name.contains(kw)) {
                result.addReason("filename_keyword_" + kw);
                keywordMatch = true;
            }
        }

        // 3. Simple text heuristic if it fails keywords (to capture files like "John_Doe.pdf")
        if (!keywordMatch) {
            // We still consider valid extensions like PDF, doc, docx as resume signals
            result.addReason("valid_resume_format_attachment");
        }

        return result;
    }

    private boolean isResumeFormat(String ext) {
        return "pdf".equalsIgnoreCase(ext) || "docx".equalsIgnoreCase(ext) || "doc".equalsIgnoreCase(ext) || "txt".equalsIgnoreCase(ext);
    }

    private String getFileExtension(File file) {
        String name = file.getName();
        int lastIdx = name.lastIndexOf('.');
        if (lastIdx == -1) return "";
        return name.substring(lastIdx + 1);
    }

    private void unzip(File zipFile, File destDir) {
        byte[] buffer = new byte[1024];
        try (ZipInputStream zis = new ZipInputStream(new FileInputStream(zipFile))) {
            ZipEntry zipEntry = zis.getNextEntry();
            while (zipEntry != null) {
                if (zipEntry.isDirectory()) {
                    zipEntry = zis.getNextEntry();
                    continue;
                }
                
                File newFile = newFile(destDir, zipEntry);
                // Create subfolders if needed
                newFile.getParentFile().mkdirs();
                
                try (FileOutputStream fos = new FileOutputStream(newFile)) {
                    int len;
                    while ((len = zis.read(buffer)) > 0) {
                        fos.write(buffer, 0, len);
                    }
                }
                log.info("Extracted ZIP entry: {}", newFile.getName());
                zipEntry = zis.getNextEntry();
            }
            zis.closeEntry();
        } catch (IOException e) {
            log.error("Failed to unzip folder: {}", e.getMessage(), e);
        }
    }

    private File newFile(File destinationDir, ZipEntry zipEntry) throws IOException {
        File destFile = new File(destinationDir, zipEntry.getName());
        String destDirPath = destinationDir.getCanonicalPath();
        String destFilePath = destFile.getCanonicalPath();

        if (!destFilePath.startsWith(destDirPath + File.separator)) {
            throw new IOException("Entry is outside of the target dir: " + zipEntry.getName());
        }

        return destFile;
    }

    private byte[] getBytesFromInputStream(InputStream is) throws IOException {
        ByteArrayOutputStream os = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int len;
        while ((len = is.read(buffer)) != -1) {
            os.write(buffer, 0, len);
        }
        return os.toByteArray();
    }

    private String computeSha256(byte[] bytes) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(bytes);
            StringBuilder sb = new StringBuilder();
            for (byte b : hash) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (Exception e) {
            throw new RuntimeException("SHA-256 algorithm missing", e);
        }
    }
}
