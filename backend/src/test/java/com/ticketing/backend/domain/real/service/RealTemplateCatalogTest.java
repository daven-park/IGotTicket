package com.ticketing.backend.domain.real.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.tuple;

class RealTemplateCatalogTest {

    @Test
    @DisplayName("UIR-MK-26 exposes exclusive sale and intermission per template")
    void list_exposesPerformanceAttributes() {
        var mapper = new ObjectMapper();
        JsonNode templates = mapper.valueToTree(new RealTemplateCatalog(1000).list().templates());
        var nodes = mapper.getNodeFactory();

        assertThat(templates)
                .extracting(template -> template.path("templateId").asText(),
                        template -> template.get("exclusiveSale"), template -> template.get("intermissionMinutes"))
                .containsExactly(
                        tuple("last-train", nodes.booleanNode(true), nodes.nullNode()),
                        tuple("new-year-orchestra", nodes.booleanNode(false), nodes.numberNode(20)),
                        tuple("wave-band", nodes.booleanNode(false), nodes.nullNode()));
    }
}
