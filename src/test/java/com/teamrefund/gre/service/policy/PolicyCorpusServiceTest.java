package com.teamrefund.gre.service.policy;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class PolicyCorpusServiceTest {
  @Test
  void ingestsAllPolicyHtmlThroughGreService() throws Exception {
    VectorStore store = mock(VectorStore.class);
    var service = new PolicyCorpusService(new PolicyIngestionService(store));
    service.ingest(Path.of("inputs/policyrag/ebay"), 800, 350);

    @SuppressWarnings("unchecked")
    ArgumentCaptor<List<Document>> batches = ArgumentCaptor.forClass(List.class);
    verify(store, times(25)).add(batches.capture());
    for (List<Document> batch : batches.getAllValues()) {
      assertFalse(batch.isEmpty());
      for (Document document : batch) {
        assertFalse(document.getText().isBlank());
        assertEquals("EBAY", document.getMetadata().get("platform"));
        assertTrue(document.getMetadata().get("sourceUrl").toString().startsWith("https://"));
      }
    }
  }
}
