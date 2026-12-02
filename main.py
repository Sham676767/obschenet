"""Интерфейс бота: ввод сообщений и вывод ответов."""

from agent import get_response


def main():
    print('ОбщеНет - учебный бот IT-поддержки общежития «Орбита».')
    print('Доступны ответы по базе и классификация. Регистрация заявок пока не работает.')
    print('Используйте только вымышленные данные. Для выхода введите /exit.')

    while True:
        try:
            message = input('\nВы: ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nБот: До свидания!')
            break

        if message.lower() == '/exit':
            print('Бот: До свидания!')
            break

        if not message:
            print('Бот: Сообщение пустое. Напишите вопрос или введите /exit.')
            continue

        # На следующем этапе здесь будет обработка команды /report.
        print('Бот:', get_response(message))


if __name__ == '__main__':
    main()
