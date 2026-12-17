package com.ticketing.game;

import com.ticketing.backend.domain.practice.service.PracticeCaller;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.MethodParameter;
import org.springframework.lang.Nullable;
import org.springframework.http.HttpHeaders;
import org.springframework.web.bind.support.WebDataBinderFactory;
import org.springframework.web.context.request.NativeWebRequest;
import org.springframework.web.method.support.*;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import java.util.Arrays;
import java.util.List;

@Configuration(proxyBeanMethods = false)
class GameWebConfig implements WebMvcConfigurer, HandlerMethodArgumentResolver {
    private final CorePracticeClient core;

    private final String[] origins;

    GameWebConfig(CorePracticeClient core, @Value("${cors.allowed-origins}") String origins) {
        this.origins = Arrays.stream(origins.split(",")).map(String::trim).filter(origin -> !origin.isEmpty())
                .toArray(String[]::new);
        this.core = core;
    }

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/practice/**").allowedOrigins(origins).allowedMethods("GET", "POST", "OPTIONS")
                .allowedHeaders("*").allowCredentials(true).maxAge(3600);
    }

    @Override
    public void addArgumentResolvers(List<HandlerMethodArgumentResolver> resolvers) {
        resolvers.add(this);
    }

    @Override
    public boolean supportsParameter(MethodParameter parameter) {
        return parameter.getParameterType() == PracticeCaller.class;
    }

    @Override
    public Object resolveArgument(MethodParameter parameter, ModelAndViewContainer context,
                                  NativeWebRequest request, WebDataBinderFactory binder) {
        String authorization = request.getHeader(HttpHeaders.AUTHORIZATION);
        boolean optional = parameter.hasParameterAnnotation(Nullable.class);
        if (optional && authorization == null) return null;
        try {
            long id = core.identify(authorization);
            return (PracticeCaller) () -> id;
        } catch (CorePracticeClient.CallerRejected rejected) {
            if (optional) return null;
            throw rejected;
        }
    }
}
