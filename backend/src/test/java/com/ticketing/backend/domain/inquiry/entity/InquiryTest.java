package com.ticketing.backend.domain.inquiry.entity;

import com.ticketing.backend.domain.user.entity.User;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

class InquiryTest {
    @Test
    void newInquiryStartsPendingAndPreservesSubmittedContent() {
        User user = mock(User.class);
        Inquiry inquiry = Inquiry.builder().user(user).title("Question").content("Question detail").build();
        assertThat(inquiry.getUser()).isSameAs(user);
        assertThat(inquiry.getTitle()).isEqualTo("Question");
        assertThat(inquiry.getContent()).isEqualTo("Question detail");
        assertThat(inquiry.getStatus()).isEqualTo(InquiryStatus.PENDING);
    }

    @Test
    void answeringIsIdempotentAndPreservesContent() {
        Inquiry inquiry = Inquiry.builder().title("Question").content("Question detail").build();
        inquiry.answer();
        assertThat(inquiry.getStatus()).isEqualTo(InquiryStatus.ANSWERED);
        inquiry.answer();
        assertThat(inquiry.getStatus()).isEqualTo(InquiryStatus.ANSWERED);
        assertThat(inquiry.getTitle()).isEqualTo("Question");
        assertThat(inquiry.getContent()).isEqualTo("Question detail");
    }
}
