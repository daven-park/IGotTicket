package com.ticketing.game;

import com.ticketing.backend.domain.practice.service.PracticeCaller;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.MethodParameter;
import org.springframework.web.bind.support.WebDataBinderFactory;
import org.springframework.web.context.request.NativeWebRequest;
import org.springframework.web.method.support.*;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import java.util.List;

@Configuration(proxyBeanMethods = false)
class GameWebConfig implements WebMvcConfigurer, HandlerMethodArgumentResolver {
    private final CorePracticeClient core;

    GameWebConfig(CorePracticeClient core) {
        this.core = core;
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
        long id = core.identify(request.getHeader("Authorization"));
        return (PracticeCaller) () -> id;
    }
}
