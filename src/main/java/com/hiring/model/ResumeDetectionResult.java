package com.hiring.model;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.ArrayList;
import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ResumeDetectionResult {
    private boolean resumeDetected;
    private List<String> detectionReason = new ArrayList<>();

    public void addReason(String reason) {
        this.detectionReason.add(reason);
    }
}
