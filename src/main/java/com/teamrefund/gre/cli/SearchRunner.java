package com.teamrefund.gre.cli;

import com.teamrefund.gre.service.policy.PolicyCorpusService;
import com.teamrefund.gre.service.policy.PolicySearchService;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
@RequiredArgsConstructor
public class SearchRunner implements ApplicationRunner {
  private final PolicyCorpusService corpusService;
  private final PolicySearchService searchService;
  private final JdbcTemplate jdbcTemplate;
  private final Environment environment;
  private final JsonMapper json = new JsonMapper();
  private final JTokkitTokenCountEstimator tokenizer = new JTokkitTokenCountEstimator();

  @Override
  public void run(ApplicationArguments args) throws Exception {
    String command = environment.getRequiredProperty("gre.rag.command");
    String table = environment.getRequiredProperty("spring.ai.vectorstore.pgvector.table-name");
    if (!table.matches("[a-z][a-z0-9_]{0,62}")) {
      throw new IllegalArgumentException("벡터 테이블 이름이 올바르지 않습니다.");
    }
    int chunkSize = environment.getRequiredProperty("gre.rag.chunk-size", Integer.class);
    int minChunkSize =
        environment.getRequiredProperty("gre.rag.min-chunk-size-chars", Integer.class);
    String model = environment.getRequiredProperty("spring.ai.openai.embedding.model");
    int dimensions =
        environment.getRequiredProperty("spring.ai.vectorstore.pgvector.dimensions", Integer.class);
    jdbcTemplate.execute(
        "CREATE TABLE IF NOT EXISTS rag_search_ingestion (vector_table text PRIMARY KEY, embedding_model text NOT NULL, dimensions integer NOT NULL, chunk_size integer NOT NULL, min_chunk_size_chars integer NOT NULL)");
    if (command.equals("ingest")) {
      if (jdbcTemplate.queryForObject("SELECT count(*) FROM " + table, Long.class) != 0) {
        throw new IllegalStateException("이미 데이터가 있는 테이블입니다. 새 GRE_RAG_TABLE을 지정하세요.");
      }
      if (chunkSize <= 0 || minChunkSize < 0) {
        throw new IllegalArgumentException("청킹 설정이 올바르지 않습니다.");
      }
      corpusService.ingest(
          Path.of(environment.getRequiredProperty("gre.rag.policy-dir")), chunkSize, minChunkSize);
      jdbcTemplate.update(
          "INSERT INTO rag_search_ingestion VALUES (?, ?, ?, ?, ?)",
          table,
          model,
          dimensions,
          chunkSize,
          minChunkSize);
      return;
    }
    if (!command.equals("search")) {
      throw new IllegalArgumentException("gre.rag.command는 ingest 또는 search여야 합니다.");
    }
    Integer completed =
        jdbcTemplate.queryForObject(
            "SELECT count(*) FROM rag_search_ingestion WHERE vector_table = ? AND embedding_model = ? AND dimensions = ? AND chunk_size = ? AND min_chunk_size_chars = ?",
            Integer.class,
            table,
            model,
            dimensions,
            chunkSize,
            minChunkSize);
    if (completed != 1) {
      throw new IllegalStateException("현재 설정으로 정상 적재된 테이블이 없습니다. 먼저 ingest를 실행하세요.");
    }

    Path queryFile = Path.of(environment.getRequiredProperty("gre.rag.query-file"));
    List<String> queries = Files.readAllLines(queryFile);
    boolean jsonl = queryFile.getFileName().toString().endsWith(".jsonl");
    if (queries.isEmpty() || queries.stream().anyMatch(String::isBlank)) {
      throw new IllegalArgumentException("검색어 파일은 비어 있거나 빈 줄을 포함할 수 없습니다.");
    }
    int topK = environment.getRequiredProperty("gre.policy.search.top-k", Integer.class);
    double threshold =
        environment.getRequiredProperty("gre.policy.search.similarity-threshold", Double.class);
    String condition = environment.getRequiredProperty("gre.rag.condition");
    Path output =
        Path.of(environment.getProperty("gre.rag.output", "results/" + condition + ".jsonl"));
    Files.createDirectories(output.toAbsolutePath().getParent());
    try (var writer =
        Files.newBufferedWriter(output, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
      for (int i = 0; i < queries.size(); i++) {
        String query = queries.get(i);
        String questionId = "Q%02d".formatted(i + 1);
        if (jsonl) {
          var question = json.readTree(query);
          questionId = question.path("question_id").asString();
          query = question.path("user_input").asString();
        }
        long start = System.nanoTime();
        var documents = searchService.search(query);
        long latencyMs = (System.nanoTime() - start) / 1_000_000;
        List<Map<String, Object>> chunks = new ArrayList<>();
        List<String> contexts = new ArrayList<>();
        int tokens = 0;
        for (var document : documents) {
          var chunk = new LinkedHashMap<String, Object>();
          chunk.put("rank", chunks.size() + 1);
          chunk.put("id", document.getId());
          chunk.put("text", document.getText());
          chunk.put("score", document.getScore());
          chunk.put("metadata", document.getMetadata());
          chunks.add(chunk);
          contexts.add(document.getText());
          tokens += tokenizer.estimate(document.getText());
        }
        var row = new LinkedHashMap<String, Object>();
        row.put("condition", condition);
        row.put("question_id", questionId);
        row.put("query", query);
        row.put("retrieved_contexts", contexts);
        row.put("retrieved_chunks", chunks);
        row.put("latency_ms", latencyMs);
        row.put("context_tokens", tokens);
        row.put(
            "settings",
            Map.of(
                "embedding_model",
                model,
                "dimensions",
                dimensions,
                "chunk_size",
                chunkSize,
                "min_chunk_size_chars",
                minChunkSize,
                "top_k",
                topK,
                "similarity_threshold",
                threshold,
                "table",
                table));
        writer.write(json.writeValueAsString(row));
        writer.newLine();
      }
    }
  }
}
